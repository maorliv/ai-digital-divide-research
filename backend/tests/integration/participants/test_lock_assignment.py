"""The lock commits in its own transaction (P6, P7, P9; criteria 11.1 to 11.12)."""

import inspect
import logging
import uuid
from datetime import timedelta

import pytest
from sqlalchemy import Engine, text
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app.modules.participants import service
from app.modules.participants.errors import (
    LockNotConfirmed,
    NoAssignment,
    ParticipantNotFound,
)
from app.modules.runtime.gateways import ParticipantsGateway


class LostCommitSession(Session):
    """Stands for a connection that fails at COMMIT.

    `server_processed=False`: the server never saw the COMMIT, so nothing is stored.
    `server_processed=True`: the COMMIT ran and only the reply was lost.
    """

    server_processed = False

    def commit(self) -> None:
        if self.server_processed:
            super().commit()
        else:
            self.rollback()
        error = OperationalError("COMMIT", None, Exception("connection lost"))
        error.connection_invalidated = True
        raise error


def _lost_commit_factory(engine: Engine, *, server_processed: bool):
    session_class = type("Lost", (LostCommitSession,), {"server_processed": server_processed})
    return lambda: session_class(bind=engine, expire_on_commit=False)


def _locked_at(db, participant_id):
    return db.participant_row(participant_id).locked_at


def test_lock_returns_the_current_values_and_stores_the_time_once(db, new_session, clock):
    seed = db.experiment()
    participant = db.participant(seed.experiment_id, seed.path_ids[0])
    row = db.participant_row(participant)
    result = service.lock_assignment(participant, session_factory=new_session, clock=clock)
    assert (result.experiment_id, result.assigned_path_id, result.definition_ref) == (
        seed.experiment_id,
        seed.path_ids[0],
        row.definition_ref,
    )
    assert result.locked_at == clock.now() == _locked_at(db, participant)


def test_a_repeat_returns_the_same_values_and_time_without_a_write(db, new_session, clock):
    seed = db.experiment()
    participant = db.participant(seed.experiment_id, seed.path_ids[0])
    first = service.lock_assignment(participant, session_factory=new_session, clock=clock)
    row = db.participant_row(participant)
    clock.set(clock.now() + timedelta(hours=3))
    second = service.lock_assignment(participant, session_factory=new_session, clock=clock)
    assert second == first
    assert db.participant_row(participant) == row


def test_lock_is_visible_to_a_new_session_even_if_the_caller_then_fails(db, new_session, clock):
    """A stub Runtime caller holds no local row lock, calls the lock, then raises."""
    seed = db.experiment()
    participant = db.participant(seed.experiment_id, seed.path_ids[0])
    caller = new_session()
    caller.execute(text("SELECT 1"))  # the caller's own open transaction
    with pytest.raises(RuntimeError):
        service.lock_assignment(participant, session_factory=new_session, clock=clock)
        raise RuntimeError("get_execution_path failed after the lock")
    caller.rollback()
    with new_session() as fresh:
        assert service.get_assignment(fresh, participant).locked is True
    assert _locked_at(db, participant) == clock.now()
    retry = service.lock_assignment(participant, session_factory=new_session, clock=clock)
    assert retry.locked_at == clock.now()


def test_unknown_participant_raises_participant_not_found(new_session, clock):
    with pytest.raises(ParticipantNotFound):
        service.lock_assignment(uuid.uuid4(), session_factory=new_session, clock=clock)


def test_unassigned_participant_raises_no_assignment_and_locks_nothing(db, new_session, clock):
    seed = db.experiment()
    participant = db.participant(seed.experiment_id)
    before = db.participant_row(participant)
    with pytest.raises(NoAssignment):
        service.lock_assignment(participant, session_factory=new_session, clock=clock)
    assert db.participant_row(participant) == before


def test_commit_lost_before_the_server_processed_it_stores_nothing_and_a_retry_locks(
    db, committed_engine, new_session, clock
):
    seed = db.experiment()
    participant = db.participant(seed.experiment_id, seed.path_ids[0])
    factory = _lost_commit_factory(committed_engine, server_processed=False)
    with pytest.raises(LockNotConfirmed):
        service.lock_assignment(participant, session_factory=factory, clock=clock)
    assert _locked_at(db, participant) is None
    retry = service.lock_assignment(participant, session_factory=new_session, clock=clock)
    assert retry.locked_at == _locked_at(db, participant) == clock.now()


def test_commit_that_ran_with_a_lost_reply_returns_the_same_values_on_retry(
    db, committed_engine, new_session, clock
):
    seed = db.experiment()
    participant = db.participant(seed.experiment_id, seed.path_ids[0])
    factory = _lost_commit_factory(committed_engine, server_processed=True)
    with pytest.raises(LockNotConfirmed):
        service.lock_assignment(participant, session_factory=factory, clock=clock)
    stored = _locked_at(db, participant)
    assert stored == clock.now()
    clock.set(clock.now() + timedelta(minutes=5))
    retry = service.lock_assignment(participant, session_factory=new_session, clock=clock)
    assert retry.locked_at == stored
    assert retry.assigned_path_id == seed.path_ids[0]


def test_an_os_level_failure_at_commit_is_unknown_not_a_rollback(db, committed_engine, clock):
    seed = db.experiment()
    participant = db.participant(seed.experiment_id, seed.path_ids[0])

    class TimedOut(Session):
        def commit(self) -> None:
            self.rollback()
            raise TimeoutError

    with pytest.raises(LockNotConfirmed):
        service.lock_assignment(
            participant,
            session_factory=lambda: TimedOut(bind=committed_engine),
            clock=clock,
        )


def test_lock_never_touches_the_callers_session_or_reports_a_start(db, new_session, clock):
    seed = db.experiment()
    participant = db.participant(seed.experiment_id, seed.path_ids[0])
    result = service.lock_assignment(participant, session_factory=new_session, clock=clock)
    assert not [f for f in type(result).model_fields if "start" in f or "progress" in f]
    assert set(type(result).model_fields) == {
        "experiment_id",
        "assigned_path_id",
        "definition_ref",
        "locked_at",
    }


def test_no_operation_releases_a_lock(db, new_session, clock):
    seed = db.experiment()
    participant = db.participant(seed.experiment_id, seed.path_ids[0], locked=True)
    service.lock_assignment(participant, session_factory=new_session, clock=clock)
    with new_session() as session:
        service.get_assignment(session, participant)
    assert _locked_at(db, participant) is not None


def test_lock_logs_no_participant_data(db, committed_engine, clock, caplog):
    seed = db.experiment()
    participant = db.participant(seed.experiment_id, seed.path_ids[0])
    code = db.participant_row(participant).code
    with caplog.at_level(logging.DEBUG), pytest.raises(LockNotConfirmed):
        service.lock_assignment(
            participant,
            session_factory=_lost_commit_factory(committed_engine, server_processed=False),
            clock=clock,
        )
    assert code not in caplog.text


def test_service_functions_match_the_participants_gateway_signature():
    gateway = {
        name: list(inspect.signature(getattr(ParticipantsGateway, name)).parameters)
        for name in ("resolve_entry", "identify_participant", "get_assignment", "lock_assignment")
    }
    for name, parameters in gateway.items():
        provided = inspect.signature(getattr(service, name)).parameters
        positional = [
            p for p, v in provided.items() if v.kind in (v.POSITIONAL_ONLY, v.POSITIONAL_OR_KEYWORD)
        ]
        assert positional == [p for p in parameters if p != "self"], name
        extras = [p for p, v in provided.items() if v.kind is v.KEYWORD_ONLY]
        assert all(provided[p].default is not inspect.Parameter.empty for p in extras)
