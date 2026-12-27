"""Entry by code, identification by credential and the assignment read (P10, P11, P12).

Real PostgreSQL. The functions are called as Runtime and AI Interaction call them: through
`participants.service` with the caller's own session.
"""

import logging
import uuid

import pytest
from pydantic import BaseModel

from app.modules.participants import service
from app.modules.participants.errors import (
    InvalidCredential,
    NoAssignment,
    ParticipantNotFound,
    UnknownParticipantCode,
)
from app.modules.participants.schemas import AssignmentView, EntryResult

SECRET = "s" * 32
FORBIDDEN_FIELD_WORDS = ("progress", "complete", "started", "timing", "duration", "status")


def _code(db, participant_id: uuid.UUID) -> str:
    return db.participant_row(participant_id).code


def _enter(new_session, clock, code: str) -> EntryResult:
    with new_session() as session:
        return service.resolve_entry(session, code, clock=clock, secret=SECRET)


def test_assigned_unlocked_participant_enters_with_locked_false(db, new_session, clock):
    seed = db.experiment()
    participant = db.participant(seed.experiment_id, seed.path_ids[0])
    row = db.participant_row(participant)
    result = _enter(new_session, clock, row.code)
    assert result.participant_id == participant
    assert result.experiment_id == seed.experiment_id
    assert result.assigned_path_id == seed.path_ids[0]
    assert result.definition_ref == row.definition_ref
    assert result.locked is False
    assert (
        service.identify_participant(result.credential, clock=clock, secret=SECRET) == participant
    )


def test_locked_participant_gets_the_locked_values_unchanged_on_reentry(db, new_session, clock):
    seed = db.experiment()
    participant = db.participant(seed.experiment_id, seed.path_ids[0], locked=True)
    row = db.participant_row(participant)
    first = _enter(new_session, clock, row.code)
    second = _enter(new_session, clock, row.code)
    assert first.locked is True
    assert (first.experiment_id, first.assigned_path_id, first.definition_ref) == (
        seed.experiment_id,
        seed.path_ids[0],
        row.definition_ref,
    )
    assert second == first


def test_unassigned_participant_raises_no_assignment_and_is_not_ready(db, new_session, clock):
    seed = db.experiment()
    participant = db.participant(seed.experiment_id)
    with pytest.raises(NoAssignment):
        _enter(new_session, clock, _code(db, participant))


@pytest.mark.parametrize(
    "raw",
    ["", "   ", "12345", "1234567", "12345a", "12 345", "١٢٣٤٥٦", "１２３４５６", "000000-"],
)
def test_malformed_code_raises_unknown_with_no_hint(new_session, clock, raw):
    with pytest.raises(UnknownParticipantCode) as caught:
        _enter(new_session, clock, raw)
    assert str(caught.value) == "" and caught.value.args == ()


def test_unknown_and_malformed_codes_are_indistinguishable(db, new_session, clock):
    seed = db.experiment()
    db.participant(seed.experiment_id, seed.path_ids[0])
    unknown = _free_code(db)
    outcomes = []
    for raw in (unknown, "abc"):
        with pytest.raises(UnknownParticipantCode) as caught:
            _enter(new_session, clock, raw)
        outcomes.append((type(caught.value), caught.value.args))
    assert outcomes[0] == outcomes[1]


def _free_code(db) -> str:
    with db.engine.connect() as conn:
        used = {r[0] for r in conn.exec_driver_sql("SELECT code FROM participants")}
    return next(f"{n:06d}" for n in range(10**6) if f"{n:06d}" not in used)


def test_code_is_trimmed_before_lookup(db, new_session, clock):
    seed = db.experiment()
    participant = db.participant(seed.experiment_id, seed.path_ids[0])
    result = _enter(new_session, clock, f"  {_code(db, participant)}\n")
    assert result.participant_id == participant


def test_repeated_reads_return_the_same_values_for_unchanged_state(db, new_session, clock):
    seed = db.experiment()
    participant = db.participant(seed.experiment_id, seed.path_ids[0])
    code = _code(db, participant)
    assert _enter(new_session, clock, code) == _enter(new_session, clock, code)
    with new_session() as session:
        assert service.get_assignment(session, participant) == service.get_assignment(
            session, participant
        )


def test_removed_assignment_is_never_returned_and_reassignment_is_reflected_at_once(
    db, new_session, clock
):
    seed = db.experiment()
    participant = db.participant(seed.experiment_id, seed.path_ids[0])
    code = _code(db, participant)
    # One long-lived session: a stale identity-map copy would show the old value.
    with new_session() as session:
        assert service.get_assignment(session, participant).assigned_path_id == seed.path_ids[0]
        session.rollback()
        db.set_path(participant, seed.path_ids[1])
        reread = service.get_assignment(session, participant)
        assert reread.assigned_path_id == seed.path_ids[1]
        assert reread.definition_ref == db.participant_row(participant).definition_ref
        session.rollback()
        db.set_path(participant, None)
        with pytest.raises(NoAssignment):
            service.get_assignment(session, participant)
        with pytest.raises(NoAssignment):
            service.resolve_entry(session, code, clock=clock, secret=SECRET)


def test_get_assignment_unknown_participant_raises_participant_not_found(new_session):
    with new_session() as session, pytest.raises(ParticipantNotFound):
        service.get_assignment(session, uuid.uuid4())


def test_reads_change_nothing(db, new_session, clock):
    seed = db.experiment()
    participant = db.participant(seed.experiment_id, seed.path_ids[0])
    before = db.participant_row(participant)
    _enter(new_session, clock, before.code)
    with new_session() as session:
        service.get_assignment(session, participant)
        session.commit()
    assert db.participant_row(participant) == before


def test_results_are_plain_dtos_with_no_progress_or_timing_field(db, new_session, clock):
    seed = db.experiment()
    participant = db.participant(seed.experiment_id, seed.path_ids[0], locked=True)
    entry = _enter(new_session, clock, _code(db, participant))
    with new_session() as session:
        view = service.get_assignment(session, participant)
    assert isinstance(entry, BaseModel) and isinstance(view, BaseModel)
    assert set(EntryResult.model_fields) == {
        "participant_id",
        "credential",
        "experiment_id",
        "assigned_path_id",
        "definition_ref",
        "locked",
    }
    assert set(AssignmentView.model_fields) == {
        "experiment_id",
        "assigned_path_id",
        "definition_ref",
        "locked",
    }
    for dto in (EntryResult, AssignmentView):
        assert not [f for f in dto.model_fields if any(w in f for w in FORBIDDEN_FIELD_WORDS)]


def test_credential_is_not_in_the_repr_of_the_result(db, new_session, clock):
    seed = db.experiment()
    participant = db.participant(seed.experiment_id, seed.path_ids[0])
    entry = _enter(new_session, clock, _code(db, participant))
    assert entry.credential not in repr(entry)


def test_identify_returns_the_participant_id_itself_without_a_database(clock):
    participant_id = uuid.uuid4()
    from app.modules.participants.credentials import issue_credential

    credential = issue_credential(SECRET, clock, participant_id)
    identified = service.identify_participant(credential, clock=clock, secret=SECRET)
    assert identified == participant_id and isinstance(identified, uuid.UUID)


@pytest.mark.parametrize("credential", ["", "v1.a.b", "garbage", "v1..", "a.b.c.d"])
def test_identify_rejects_an_invalid_credential_without_a_hint(clock, credential):
    with pytest.raises(InvalidCredential) as caught:
        service.identify_participant(credential, clock=clock, secret=SECRET)
    assert caught.value.args == ()


def test_reassignment_unassignment_and_later_entry_do_not_invalidate_a_credential(
    db, new_session, clock
):
    seed = db.experiment()
    participant = db.participant(seed.experiment_id, seed.path_ids[0])
    code = _code(db, participant)
    earlier = _enter(new_session, clock, code)
    db.set_path(participant, seed.path_ids[1])
    later = _enter(new_session, clock, code)
    db.set_path(participant, None)
    for entry in (earlier, later):
        assert (
            service.identify_participant(entry.credential, clock=clock, secret=SECRET)
            == participant
        )


def test_entry_logs_neither_the_code_nor_the_credential_nor_the_secret(
    db, new_session, clock, caplog
):
    seed = db.experiment()
    participant = db.participant(seed.experiment_id, seed.path_ids[0])
    code = _code(db, participant)
    with caplog.at_level(logging.DEBUG):
        entry = _enter(new_session, clock, code)
        service.identify_participant(entry.credential, clock=clock, secret=SECRET)
        with pytest.raises(InvalidCredential):
            service.identify_participant(entry.credential + "x", clock=clock, secret=SECRET)
    for secret_text in (code, entry.credential, SECRET):
        assert secret_text not in caplog.text
