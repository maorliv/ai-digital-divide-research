"""First start: lock, path loading and row creation (Spec 03, task 3.1; Requirements 1.4 to 1.7,
4.8, 11.1, 11.2). Exercised on the service because the route returns activity content only
once task 3.2 exists."""

import threading
import uuid
from datetime import timedelta

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, func, select, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from app.core.ids import EntityId, new_id
from app.modules.runtime.gateways import (
    ExecutionPath,
    NoAssignment,
    PathActivity,
    PathNotFound,
)
from app.modules.runtime.models import ActivityProgress, Participation
from app.modules.runtime.service import RuntimeService, StartUnavailable
from tests.fakes.experiments import FakeExperiments
from tests.fakes.participants import FakeParticipants

CODE = "SYN-001"


class Setup:
    def __init__(self, participants: FakeParticipants, experiments: FakeExperiments) -> None:
        self.participants = participants
        self.experiments = experiments
        self.participant_id = participants.add_participant(CODE)
        self.experiment_id = new_id()

    def path(self, ai_flags=(False, True)) -> tuple[EntityId, EntityId, ExecutionPath]:
        path_id, ref = new_id(), new_id()
        path = ExecutionPath(
            experiment_id=self.experiment_id,
            activities=tuple(
                PathActivity(
                    activity_id=new_id(),
                    position=i + 1,
                    task_id=new_id(),
                    task_variant_id=new_id(),
                    condition_id=new_id(),
                    ai_access_allowed=flag,
                )
                for i, flag in enumerate(ai_flags)
            ),
        )
        self.experiments.add_path(path_id, ref, path)
        return path_id, ref, path

    def assign(self, path_id: EntityId, ref: EntityId) -> None:
        self.participants.assign(self.participant_id, self.experiment_id, path_id, ref)


@pytest.fixture
def setup(participants, experiments) -> Setup:
    return Setup(participants, experiments)


@pytest.fixture
def service(session, clock, participants, experiments) -> RuntimeService:
    return RuntimeService(session, clock, participants, experiments)


def _rows(db: Session) -> list[ActivityProgress]:
    return list(db.scalars(select(ActivityProgress).order_by(ActivityProgress.position)))


def test_first_start_copies_lock_and_path_values(service, session, setup, clock):
    path_id, ref, path = setup.path()
    setup.assign(path_id, ref)

    participation = service.first_start(setup.participant_id)

    assert participation.participant_id == setup.participant_id
    assert (participation.experiment_id, participation.path_id) == (setup.experiment_id, path_id)
    assert participation.definition_ref == ref
    assert participation.locked_at == clock.now()
    rows = _rows(session)
    assert [r.activity_id for r in rows] == [a.activity_id for a in path.activities]
    assert [r.state for r in rows] == ["not_started", "not_started"]
    assert [r.ai_access_allowed for r in rows] == [False, True]
    assert [r.condition_id for r in rows] == [a.condition_id for a in path.activities]
    assert all(r.started_at is None for r in rows)


def test_existing_participation_is_returned_without_another_lock(service, session, setup):
    path_id, ref, _ = setup.path()
    setup.assign(path_id, ref)

    first = service.first_start(setup.participant_id)
    second = service.first_start(setup.participant_id)

    assert second.id == first.id
    assert setup.participants.calls["lock_assignment"] == 1
    assert len(_rows(session)) == 2


def test_reassignment_before_the_lock_is_used(service, session, setup):
    old_path, old_ref, _ = setup.path()
    setup.assign(old_path, old_ref)
    new_path, new_ref, new = setup.path(ai_flags=(True,))
    setup.assign(new_path, new_ref)

    participation = service.first_start(setup.participant_id)

    assert (participation.path_id, participation.definition_ref) == (new_path, new_ref)
    assert [r.activity_id for r in _rows(session)] == [new.activities[0].activity_id]


def test_no_assignment_propagates_and_writes_nothing(service, session, setup):
    with pytest.raises(NoAssignment):
        service.first_start(setup.participant_id)
    assert _rows(session) == []
    assert session.scalar(select(func.count()).select_from(Participation)) == 0


def test_path_failure_after_acknowledged_lock_keeps_lock_and_retry_reuses_it(
    service, session, setup, clock
):
    path_id, ref, _ = setup.path()
    setup.assign(path_id, ref)
    setup.experiments.raise_on["get_execution_path"] = PathNotFound()

    with pytest.raises(StartUnavailable):
        service.first_start(setup.participant_id)

    locked_at = clock.now()
    # The lock stays in the provider, which holds it independently of Runtime's session.
    assert setup.participants.get_assignment(session, setup.participant_id).locked
    assert _rows(session) == []
    assert session.scalar(select(func.count()).select_from(Participation)) == 0

    clock.set(locked_at + timedelta(minutes=5))
    del setup.experiments.raise_on["get_execution_path"]
    participation = service.first_start(setup.participant_id)

    assert participation.locked_at == locked_at
    assert len(_rows(session)) == 2


@pytest.mark.parametrize("bad_path", ["empty", "other_experiment"])
def test_unusable_path_starts_nothing(service, session, setup, bad_path):
    path_id, ref, _ = setup.path(ai_flags=() if bad_path == "empty" else (False,))
    if bad_path == "other_experiment":
        setup.experiment_id = new_id()
        setup.experiments.add_path(
            path_id, ref, ExecutionPath(experiment_id=new_id(), activities=_one_activity())
        )
    setup.assign(path_id, ref)

    with pytest.raises(StartUnavailable):
        service.first_start(setup.participant_id)

    assert _rows(session) == []
    assert session.scalar(select(func.count()).select_from(Participation)) == 0


def _one_activity() -> tuple[PathActivity, ...]:
    return (
        PathActivity(
            activity_id=new_id(),
            position=1,
            task_id=new_id(),
            task_variant_id=new_id(),
            condition_id=new_id(),
            ai_access_allowed=False,
        ),
    )


def test_unknown_lock_outcome_starts_nothing_and_retry_stores_the_lock_result(
    service, session, setup, clock
):
    path_id, ref, _ = setup.path()
    setup.assign(path_id, ref)
    setup.participants.raise_on["lock_assignment"] = TimeoutError()

    with pytest.raises(StartUnavailable):
        service.first_start(setup.participant_id)

    assert _rows(session) == []
    assert setup.experiments.calls["get_execution_path"] == 0

    del setup.participants.raise_on["lock_assignment"]
    participation = service.first_start(setup.participant_id)
    assert participation.locked_at == clock.now()
    assert len(_rows(session)) == 2


def test_parallel_first_calls_create_one_participation(
    test_database_url, clock, participants, experiments
):
    parsed = make_url(test_database_url)
    name = f"{parsed.database}_first_{uuid.uuid4().hex[:8]}"
    admin = create_engine(parsed.set(database="postgres"), isolation_level="AUTOCOMMIT")
    with admin.connect() as c:
        c.execute(text(f'CREATE DATABASE "{name}"'))
    engine = create_engine(parsed.set(database=name))
    try:
        cfg = Config("alembic.ini")
        with engine.begin() as conn:
            cfg.attributes["connection"] = conn
            command.upgrade(cfg, "head")

        fixture = Setup(participants, experiments)
        path_id, ref, _ = fixture.path()
        fixture.assign(path_id, ref)

        threads = 6
        barrier = threading.Barrier(threads)
        results: list[EntityId] = []
        errors: list[BaseException] = []

        def worker() -> None:
            try:
                with Session(engine) as db:
                    service = RuntimeService(db, clock, participants, experiments)
                    barrier.wait()
                    results.append(service.first_start(fixture.participant_id).id)
            except BaseException as exc:  # noqa: BLE001 - reported by the assertion below
                errors.append(exc)

        workers = [threading.Thread(target=worker) for _ in range(threads)]
        for w in workers:
            w.start()
        for w in workers:
            w.join()

        assert errors == []
        assert len(set(results)) == 1
        with Session(engine) as db:
            assert db.scalar(select(func.count()).select_from(Participation)) == 1
            assert db.scalar(select(func.count()).select_from(ActivityProgress)) == 2
    finally:
        engine.dispose()
        with admin.connect() as c:
            c.execute(text(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)'))
        admin.dispose()
