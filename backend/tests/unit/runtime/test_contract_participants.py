"""Consumed contract `participant-entry-and-assignment.md`: DTO fields, error names and the
behavior of the fake, so the fake cannot drift from the contract."""

import inspect
import uuid
from datetime import UTC, datetime, timedelta

import pytest

from app.core.clock import FixedClock
from app.modules.runtime import gateways
from app.modules.runtime.gateways import (
    Assignment,
    EntryResolution,
    InvalidCredential,
    LockedAssignment,
    NoAssignment,
    ParticipantNotFound,
    ParticipantsGateway,
    UnknownParticipantCode,
)
from app.modules.runtime.service import RuntimeService
from tests.fakes.experiments import FakeExperiments
from tests.fakes.participants import FakeParticipants

# The fake ignores the session; reads still take it first (shared-conventions.md, decision 9).
NO_DB = None

T0 = datetime(2026, 1, 1, 12, 0, tzinfo=UTC)


@pytest.fixture
def clock() -> FixedClock:
    return FixedClock(T0)


@pytest.fixture
def fake(clock) -> FakeParticipants:
    return FakeParticipants(clock)


def _assigned(fake: FakeParticipants, code: str = "123456") -> tuple[uuid.UUID, tuple]:
    participant_id = fake.add_participant(code)
    values = (uuid.uuid4(), uuid.uuid4(), uuid.uuid4())
    fake.assign(participant_id, *values)
    return participant_id, values


@pytest.mark.parametrize(
    ("dto", "fields"),
    [
        (
            EntryResolution,
            {
                "participant_id",
                "credential",
                "experiment_id",
                "assigned_path_id",
                "definition_ref",
                "locked",
            },
        ),
        (Assignment, {"experiment_id", "assigned_path_id", "definition_ref", "locked"}),
        (LockedAssignment, {"experiment_id", "assigned_path_id", "definition_ref", "locked_at"}),
    ],
)
def test_dto_fields_match_the_contract(dto, fields):
    assert set(dto.model_fields) == fields


@pytest.mark.parametrize(
    "name", ["UnknownParticipantCode", "NoAssignment", "InvalidCredential", "ParticipantNotFound"]
)
def test_named_errors_exist(name):
    error = getattr(gateways, name)
    assert issubclass(error, Exception)
    assert error.__name__ == name


def test_fake_has_the_gateway_signatures(fake):
    assert isinstance(fake, ParticipantsGateway)
    for name, member in inspect.getmembers(ParticipantsGateway, inspect.isfunction):
        if name.startswith("_"):
            continue
        assert inspect.signature(getattr(FakeParticipants, name)) == inspect.signature(member)


def test_service_accepts_the_fakes_as_collaborators(fake, clock):
    service = RuntimeService(NO_DB, clock, fake, FakeExperiments())
    assert service.participants is fake


def test_unknown_code_is_rejected(fake):
    with pytest.raises(UnknownParticipantCode):
        fake.resolve_entry(NO_DB, "000000")


def test_unassigned_participant_raises_no_assignment_everywhere(fake):
    participant_id = fake.add_participant("123456")
    with pytest.raises(NoAssignment):
        fake.resolve_entry(NO_DB, "123456")
    with pytest.raises(NoAssignment):
        fake.get_assignment(NO_DB, participant_id)
    with pytest.raises(NoAssignment):
        fake.lock_assignment(participant_id)


def test_unknown_participant_id_raises_participant_not_found(fake):
    with pytest.raises(ParticipantNotFound):
        fake.get_assignment(NO_DB, uuid.uuid4())
    with pytest.raises(ParticipantNotFound):
        fake.lock_assignment(uuid.uuid4())


def test_entry_issues_a_credential_that_identifies_the_participant_and_does_not_lock(fake):
    participant_id, (experiment_id, path_id, definition_ref) = _assigned(fake)

    entry = fake.resolve_entry(NO_DB, "123456")

    assert entry == EntryResolution(
        participant_id=participant_id,
        credential=entry.credential,
        experiment_id=experiment_id,
        assigned_path_id=path_id,
        definition_ref=definition_ref,
        locked=False,
    )
    assert fake.identify_participant(entry.credential) == participant_id
    assert fake.calls["lock_assignment"] == 0


def test_invalid_credential_is_rejected(fake):
    with pytest.raises(InvalidCredential):
        fake.identify_participant("not-a-credential")


def test_lock_is_idempotent_and_keeps_the_first_locked_at(fake, clock):
    participant_id, (experiment_id, path_id, definition_ref) = _assigned(fake)

    first = fake.lock_assignment(participant_id)
    clock.set(T0 + timedelta(minutes=5))
    second = fake.lock_assignment(participant_id)

    assert (
        first
        == second
        == LockedAssignment(
            experiment_id=experiment_id,
            assigned_path_id=path_id,
            definition_ref=definition_ref,
            locked_at=T0,
        )
    )
    assert fake.get_assignment(NO_DB, participant_id).locked is True


def test_lock_returns_the_values_of_a_reassignment_applied_before_it(fake):
    participant_id, _ = _assigned(fake)
    fake.resolve_entry(NO_DB, "123456")
    new_values = (uuid.uuid4(), uuid.uuid4(), uuid.uuid4())
    fake.assign(participant_id, *new_values)

    locked = fake.lock_assignment(participant_id)

    assert (locked.experiment_id, locked.assigned_path_id, locked.definition_ref) == new_values
