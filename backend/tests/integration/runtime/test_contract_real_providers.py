"""Contract conformance against the real `participants` and `experiments` modules (Spec 03,
task 8.1; Requirements 1.4, 1.5, 1.7).

The same contract cases as `tests/unit/runtime/test_contract_*.py`, which check the fakes, run
here against the providers on a committed database, plus the lock-survives-path-failure and
reassignment-before-lock cases against the real Spec 02 lock.
"""

import inspect
import typing
import uuid
from collections.abc import Iterator
from dataclasses import dataclass

import pytest
from sqlalchemy import Engine, func, select, text
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings
from app.modules.experiments import errors as experiments_errors
from app.modules.experiments import schemas as experiments_schemas
from app.modules.experiments import service as real_experiments
from app.modules.experiments.seed import SEED_EXPERIMENT_ID, seed_experiments
from app.modules.participants import errors as participants_errors
from app.modules.participants import schemas as participants_schemas
from app.modules.participants import service as real_participants
from app.modules.runtime import gateways
from app.modules.runtime.gateways import (
    DefinitionRefNotFound,
    ExperimentsGateway,
    InvalidCredential,
    NoAssignment,
    ParticipantNotFound,
    ParticipantsGateway,
    PathNotFound,
    TaskVariantNotFound,
    UnknownParticipantCode,
)
from app.modules.runtime.models import ActivityProgress, Participation
from app.modules.runtime.service import RuntimeService, StartUnavailable
from tests.integration.participants.conftest import (  # noqa: F401  (fixture)
    NOW,
    Db,
    committed_engine,
)

SECRET = "c" * 32


@dataclass(frozen=True)
class Definition:
    experiment_id: uuid.UUID
    path_ids: tuple[uuid.UUID, uuid.UUID]
    ref: uuid.UUID


@pytest.fixture(scope="module")
def definition(committed_engine: Engine) -> Definition:  # noqa: F811
    """The Minimum seed experiment, frozen once for the module."""
    with Session(bind=committed_engine) as db:
        seed_experiments(db, "minimum")
        ref = uuid.uuid4()
        db.execute(
            text("UPDATE experiments SET frozen_at = :n, definition_ref = :r WHERE id = :i"),
            {"n": NOW, "r": ref, "i": SEED_EXPERIMENT_ID},
        )
        path_ids = db.scalars(
            text("SELECT id FROM execution_paths WHERE experiment_id = :i ORDER BY name_key"),
            {"i": SEED_EXPERIMENT_ID},
        ).all()
        db.commit()
    return Definition(SEED_EXPERIMENT_ID, (path_ids[0], path_ids[1]), ref)


@pytest.fixture(autouse=True)
def real_lock(monkeypatch, committed_engine: Engine) -> None:  # noqa: F811
    """The real provider, with a known secret and its lock sessions on the test database."""
    settings = get_settings().model_copy(update={"participant_credential_secret": SECRET})
    monkeypatch.setattr(real_participants, "get_settings", lambda: settings)
    monkeypatch.setattr(
        real_participants,
        "_lock_sessions",
        sessionmaker(bind=committed_engine, expire_on_commit=False),
    )


@pytest.fixture
def db(committed_engine: Engine) -> Db:  # noqa: F811
    return Db(committed_engine)


@pytest.fixture
def new_session(committed_engine: Engine) -> Iterator:  # noqa: F811
    opened: list[Session] = []

    def factory() -> Session:
        session = sessionmaker(bind=committed_engine, expire_on_commit=False)()
        opened.append(session)
        return session

    yield factory
    for session in opened:
        session.close()


def _assigned(db: Db, definition: Definition, path_index: int = 0) -> uuid.UUID:
    return db.participant(
        definition.experiment_id,
        definition.path_ids[path_index],
        definition_ref=definition.ref,
    )


def _reassign(db: Db, participant_id: uuid.UUID, path_id: uuid.UUID) -> None:
    with db.engine.begin() as conn:
        conn.execute(
            text("UPDATE participants SET assigned_path_id = :p WHERE id = :i"),
            {"p": path_id, "i": participant_id},
        )


def _positional(function) -> list[str]:
    return [
        name
        for name, parameter in inspect.signature(function).parameters.items()
        if parameter.kind is not inspect.Parameter.KEYWORD_ONLY and name != "self"
    ]


# DTOs, error names and signatures


@pytest.mark.parametrize(
    ("consumed", "provided"),
    [
        (gateways.EntryResolution, participants_schemas.EntryResult),
        (gateways.Assignment, participants_schemas.AssignmentView),
        (gateways.LockedAssignment, participants_schemas.LockedAssignment),
        (gateways.ExecutionPath, experiments_schemas.ExecutionPathOut),
        (gateways.PathActivity, experiments_schemas.PathActivityOut),
        (gateways.TaskVariantContent, experiments_schemas.TaskVariantContentOut),
    ],
)
def test_provider_dto_fields_match_the_consumed_dto(consumed, provided):
    assert set(provided.model_fields) == set(consumed.model_fields)


def test_provider_content_carries_the_typed_content_keys():
    # The provider's content is a union keyed by `task_type`; every member carries the keys.
    union = experiments_schemas.TaskVariantContentOut.model_fields["content"].annotation
    members = [typing.get_args(m)[0] for m in typing.get_args(union)]
    assert {m.__name__ for m in members} == {"PlainTextContent", "MobilePlanContent"}
    for member in members:
        assert set(gateways.TaskContent.model_fields) <= set(member.model_fields)


@pytest.mark.parametrize(
    ("name", "provider"),
    [
        ("UnknownParticipantCode", participants_errors),
        ("NoAssignment", participants_errors),
        ("InvalidCredential", participants_errors),
        ("ParticipantNotFound", participants_errors),
        ("PathNotFound", experiments_errors),
        ("DefinitionRefNotFound", experiments_errors),
        ("TaskVariantNotFound", experiments_errors),
    ],
)
def test_named_errors_are_the_providers_classes(name, provider):
    assert getattr(gateways, name) is getattr(provider, name)


@pytest.mark.parametrize(
    ("gateway", "provider"),
    [(ParticipantsGateway, real_participants), (ExperimentsGateway, real_experiments)],
)
def test_provider_has_the_gateway_signatures(gateway, provider):
    assert isinstance(provider, gateway)
    for name, member in inspect.getmembers(gateway, inspect.isfunction):
        if name.startswith("_"):
            continue
        function = getattr(provider, name)
        assert _positional(function) == _positional(member), name
        # Extra parameters are keyword-only with defaults, so Runtime's calls stay valid.
        extras = set(inspect.signature(function).parameters) - set(_positional(member))
        for extra in extras:
            parameter = inspect.signature(function).parameters[extra]
            assert parameter.kind is inspect.Parameter.KEYWORD_ONLY, (name, extra)
            assert parameter.default is not inspect.Parameter.empty, (name, extra)


# participant-entry-and-assignment.md


def test_unknown_code_is_rejected(new_session):
    with pytest.raises(UnknownParticipantCode):
        real_participants.resolve_entry(new_session(), "000000")


def test_unassigned_participant_raises_no_assignment_everywhere(new_session, db, definition):
    participant_id = db.participant(definition.experiment_id)
    code = db.participant_row(participant_id).code
    with pytest.raises(NoAssignment):
        real_participants.resolve_entry(new_session(), code)
    with pytest.raises(NoAssignment):
        real_participants.get_assignment(new_session(), participant_id)
    with pytest.raises(NoAssignment):
        real_participants.lock_assignment(participant_id)


def test_unknown_participant_id_raises_participant_not_found(new_session):
    with pytest.raises(ParticipantNotFound):
        real_participants.get_assignment(new_session(), uuid.uuid4())
    with pytest.raises(ParticipantNotFound):
        real_participants.lock_assignment(uuid.uuid4())


def test_entry_issues_a_credential_that_identifies_the_participant_and_does_not_lock(
    new_session, db, definition
):
    participant_id = _assigned(db, definition)

    entry = real_participants.resolve_entry(new_session(), db.participant_row(participant_id).code)

    assert entry.model_dump(exclude={"credential"}) == {
        "participant_id": participant_id,
        "experiment_id": definition.experiment_id,
        "assigned_path_id": definition.path_ids[0],
        "definition_ref": definition.ref,
        "locked": False,
    }
    assert real_participants.identify_participant(entry.credential) == participant_id
    assert db.participant_row(participant_id).locked_at is None


def test_invalid_credential_is_rejected():
    with pytest.raises(InvalidCredential):
        real_participants.identify_participant("not-a-credential")


def test_lock_is_idempotent_and_keeps_the_first_locked_at(new_session, db, definition):
    participant_id = _assigned(db, definition)

    first = real_participants.lock_assignment(participant_id)
    second = real_participants.lock_assignment(participant_id)

    assert first == second
    assert (first.experiment_id, first.assigned_path_id, first.definition_ref) == (
        definition.experiment_id,
        definition.path_ids[0],
        definition.ref,
    )
    assert first.locked_at == db.participant_row(participant_id).locked_at
    assert real_participants.get_assignment(new_session(), participant_id).locked is True


def test_lock_returns_the_values_of_a_reassignment_applied_before_it(new_session, db, definition):
    participant_id = _assigned(db, definition)
    real_participants.resolve_entry(new_session(), db.participant_row(participant_id).code)
    _reassign(db, participant_id, definition.path_ids[1])

    locked = real_participants.lock_assignment(participant_id)

    assert locked.assigned_path_id == definition.path_ids[1]


# experiment-definition-access.md


def test_execution_path_is_returned_for_its_reference(new_session, definition):
    path = real_experiments.get_execution_path(
        new_session(), definition.path_ids[0], definition.ref
    )

    assert path.experiment_id == definition.experiment_id
    assert [a.position for a in path.activities] == [1, 2]
    assert [a.ai_access_allowed for a in path.activities] == [False, True]


def test_unknown_path_raises_path_not_found(new_session, definition):
    with pytest.raises(PathNotFound):
        real_experiments.get_execution_path(new_session(), uuid.uuid4(), definition.ref)


def test_known_path_under_an_unknown_reference_raises_definition_ref_not_found(
    new_session, definition
):
    with pytest.raises(DefinitionRefNotFound):
        real_experiments.get_execution_path(new_session(), definition.path_ids[0], uuid.uuid4())


def test_content_is_returned_for_its_variant_and_reference(new_session, definition):
    session = new_session()
    variant = (
        real_experiments.get_execution_path(session, definition.path_ids[0], definition.ref)
        .activities[0]
        .task_variant_id
    )

    content = real_experiments.get_task_variant_content(session, variant, definition.ref)

    assert content.instructions
    assert (content.content.task_type, content.content.schema_version) == ("plain_text", 1)


def test_content_under_an_unknown_reference_raises_definition_ref_not_found(
    new_session, definition
):
    session = new_session()
    variant = (
        real_experiments.get_execution_path(session, definition.path_ids[0], definition.ref)
        .activities[0]
        .task_variant_id
    )
    with pytest.raises(DefinitionRefNotFound):
        real_experiments.get_task_variant_content(session, variant, uuid.uuid4())


def test_variant_outside_the_reference_raises_task_variant_not_found(new_session, definition):
    with pytest.raises(TaskVariantNotFound):
        real_experiments.get_task_variant_content(new_session(), uuid.uuid4(), definition.ref)


# Runtime with the real Spec 02 lock


class FailingPath:
    """The real experiments provider whose path read fails until `recover()`."""

    def __init__(self) -> None:
        self.failing = True

    def recover(self) -> None:
        self.failing = False

    def get_execution_path(self, db, path_id, definition_ref):
        if self.failing:
            raise PathNotFound
        return real_experiments.get_execution_path(db, path_id, definition_ref)

    def get_task_variant_content(self, db, task_variant_id, definition_ref):
        return real_experiments.get_task_variant_content(db, task_variant_id, definition_ref)


def _participation_count(session: Session, participant_id: uuid.UUID) -> int:
    return session.scalar(
        select(func.count())
        .select_from(Participation)
        .where(Participation.participant_id == participant_id)
    )


def test_lock_survives_a_path_failure_and_the_retry_reuses_it(new_session, db, definition, clock):
    participant_id = _assigned(db, definition)
    experiments = FailingPath()

    with pytest.raises(StartUnavailable):
        RuntimeService(new_session(), clock, real_participants, experiments).first_start(
            participant_id
        )

    # Seen from a second session: the lock committed and Runtime wrote nothing.
    observer = new_session()
    assert real_participants.get_assignment(observer, participant_id).locked is True
    locked_at = db.participant_row(participant_id).locked_at
    assert locked_at is not None
    assert _participation_count(observer, participant_id) == 0

    experiments.recover()
    participation = RuntimeService(
        new_session(), clock, real_participants, experiments
    ).first_start(participant_id)

    assert participation.locked_at == locked_at
    assert (participation.path_id, participation.definition_ref) == (
        definition.path_ids[0],
        definition.ref,
    )
    assert db.participant_row(participant_id).locked_at == locked_at


def test_reassignment_before_the_lock_is_what_runtime_stores(new_session, db, definition, clock):
    participant_id = _assigned(db, definition)
    entry = real_participants.resolve_entry(new_session(), db.participant_row(participant_id).code)
    assert entry.assigned_path_id == definition.path_ids[0]
    _reassign(db, participant_id, definition.path_ids[1])

    session = new_session()
    participation = RuntimeService(session, clock, real_participants, real_experiments).first_start(
        participant_id
    )

    assert (participation.path_id, participation.definition_ref) == (
        definition.path_ids[1],
        definition.ref,
    )
    expected = real_experiments.get_execution_path(
        new_session(), definition.path_ids[1], definition.ref
    )
    rows = new_session().scalars(
        select(ActivityProgress)
        .where(ActivityProgress.participation_id == participation.id)
        .order_by(ActivityProgress.position)
    )
    assert [(r.activity_id, r.ai_access_allowed) for r in rows] == [
        (a.activity_id, a.ai_access_allowed) for a in expected.activities
    ]
