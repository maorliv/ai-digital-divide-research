"""Lost connections and confirmed rollbacks on the real connection (P4, P19, P21).

Every check reads the stored state from a new connection.
"""

import psycopg
import pytest
from psycopg import errors as pg_errors
from sqlalchemy import event, text
from sqlalchemy.exc import DBAPIError, OperationalError

from app.modules.participants import service
from app.modules.participants.errors import (
    AssignmentChanged,
    AssignmentLocked,
    AssignmentNotConfirmed,
    AssignmentNotSaved,
)
from app.modules.participants.outcomes import is_confirmed_rollback
from tests.integration.participants.conftest import BASE

CONFIRMATION = "confirm-1"
OPERATIONS = ["assign", "reassign", "unassign"]


def _run(op, new_session, fake, clock, seed, participant, *, expected=service.UNSET, hook=None):
    """One write from a new session. `hook` receives that session before the call."""
    session = new_session()
    if hook is not None:
        hook(session)
    if op == "unassign":
        return service.unassign_path(session, clock, participant, expected)
    target = seed.path_ids[1] if op == "reassign" else seed.path_ids[0]
    return service.assign_path(
        session, fake, clock, participant, target, CONFIRMATION, expected_path_id=expected
    )


def _setup(db, op, frozen):
    seed = db.experiment(frozen=frozen)
    ref = db.experiment_row(seed.experiment_id).definition_ref
    start = None if op == "assign" else seed.path_ids[0]
    participant = db.participant(seed.experiment_id, start, definition_ref=ref)
    return seed, participant, start


def _terminate_backend_before_commit(engine):
    def attach(session):
        @event.listens_for(session, "before_commit", once=True)
        def kill(_session):
            pid = _session.execute(text("SELECT pg_backend_pid()")).scalar_one()
            with engine.connect() as admin:
                admin.execute(text("SELECT pg_terminate_backend(:p)"), {"p": pid})
                admin.commit()

    return attach


def _lose_reply_after_commit(monkeypatch, engine):
    original = engine.dialect.do_commit

    def commit_then_lose_reply(dbapi_connection):
        original(dbapi_connection)
        raise psycopg.OperationalError("consuming input failed: server closed the connection")

    monkeypatch.setattr(engine.dialect, "do_commit", commit_then_lose_reply)


@pytest.mark.parametrize("frozen", [False, True])
@pytest.mark.parametrize("op", OPERATIONS)
def test_backend_terminated_before_commit_stores_nothing_and_reports_unknown(
    db, new_session, fake, clock, op, frozen
):
    seed, participant, start = _setup(db, op, frozen)
    before_participant = db.participant_row(participant)
    before_experiment = db.experiment_row(seed.experiment_id)

    with pytest.raises(AssignmentNotConfirmed):
        _run(
            op,
            new_session,
            fake,
            clock,
            seed,
            participant,
            hook=_terminate_backend_before_commit(db.engine),
        )

    assert db.participant_row(participant) == before_participant
    assert db.experiment_row(seed.experiment_id) == before_experiment
    assert before_participant.assigned_path_id == start


@pytest.mark.parametrize("frozen", [False, True])
@pytest.mark.parametrize("op", OPERATIONS)
def test_lost_commit_reply_stores_assignment_and_freeze_together_and_reports_unknown(
    db, new_session, fake, clock, monkeypatch, op, frozen
):
    seed, participant, _ = _setup(db, op, frozen)
    _lose_reply_after_commit(monkeypatch, db.engine)

    with pytest.raises(AssignmentNotConfirmed):
        _run(op, new_session, fake, clock, seed, participant)

    monkeypatch.undo()
    row = db.participant_row(participant)
    experiment = db.experiment_row(seed.experiment_id)
    if op == "unassign":
        assert row.assigned_path_id is None
        assert row.definition_ref is None
    else:
        expected_path = seed.path_ids[1] if op == "reassign" else seed.path_ids[0]
        assert row.assigned_path_id == expected_path
        # The freeze is stored with the assignment, whatever the earlier state was.
        assert experiment.frozen_at is not None
        assert row.definition_ref == experiment.definition_ref


def test_confirmed_rollback_of_the_commit_is_not_saved_and_stores_nothing(
    db, new_session, fake, clock, monkeypatch
):
    seed, participant, _ = _setup(db, "assign", frozen=False)
    original_rollback = db.engine.dialect.do_rollback

    def server_refuses_commit(dbapi_connection):
        original_rollback(dbapi_connection)
        raise pg_errors.SerializationFailure("could not serialize access")

    monkeypatch.setattr(db.engine.dialect, "do_commit", server_refuses_commit)

    with pytest.raises(AssignmentNotSaved):
        _run("assign", new_session, fake, clock, seed, participant)

    monkeypatch.undo()
    assert db.participant_row(participant).assigned_path_id is None
    assert db.experiment_row(seed.experiment_id).frozen_at is None


def test_unknown_outcome_over_http_names_no_state(db, client, monkeypatch):
    seed, participant, _ = _setup(db, "assign", frozen=False)
    _lose_reply_after_commit(monkeypatch, db.engine)

    response = client.put(
        f"{BASE}/participants/{participant}/assignment",
        json={"path_id": str(seed.path_ids[0]), "confirmation": CONFIRMATION},
    )

    assert response.status_code == 503
    assert response.json() == {"detail": {"code": "ASSIGNMENT_NOT_CONFIRMED", "outcome": "unknown"}}


def test_confirmed_failure_over_http_is_refused_not_unknown(db, client, fake):
    seed = db.experiment()
    other = db.experiment()
    participant = db.participant(seed.experiment_id)
    fake.skip_ownership_check = True

    response = client.put(
        f"{BASE}/participants/{participant}/assignment",
        json={"path_id": str(other.path_ids[0]), "confirmation": CONFIRMATION},
    )

    assert response.status_code == 500
    assert response.json() == {"detail": {"code": "ASSIGNMENT_NOT_SAVED", "outcome": "refused"}}


# Explicit retries after an unknown outcome send the original expected state.


def test_retry_assigns_when_nothing_was_stored(db, new_session, fake, clock):
    seed, participant, _ = _setup(db, "assign", frozen=False)
    with pytest.raises(AssignmentNotConfirmed):
        _run(
            "assign",
            new_session,
            fake,
            clock,
            seed,
            participant,
            expected=None,
            hook=_terminate_backend_before_commit(db.engine),
        )

    state = _run("assign", new_session, fake, clock, seed, participant, expected=None)

    assert state.status == "assigned"
    assert db.participant_row(participant).assigned_path_id == seed.path_ids[0]
    assert db.experiment_row(seed.experiment_id).frozen_at is not None


def test_retry_is_a_success_without_a_write_when_the_target_is_current(
    db, new_session, fake, clock, monkeypatch
):
    seed, participant, _ = _setup(db, "assign", frozen=False)
    _lose_reply_after_commit(monkeypatch, db.engine)
    with pytest.raises(AssignmentNotConfirmed):
        _run("assign", new_session, fake, clock, seed, participant, expected=None)
    monkeypatch.undo()
    calls = fake.commit_calls

    state = _run("assign", new_session, fake, clock, seed, participant, expected=None)

    assert state.status == "assigned"
    assert fake.commit_calls == calls


def test_retry_after_a_competing_change_gives_assignment_changed(db, new_session, fake, clock):
    seed, participant, _ = _setup(db, "assign", frozen=False)
    with pytest.raises(AssignmentNotConfirmed):
        _run(
            "assign",
            new_session,
            fake,
            clock,
            seed,
            participant,
            expected=None,
            hook=_terminate_backend_before_commit(db.engine),
        )
    db.set_path(participant, seed.path_ids[1])

    with pytest.raises(AssignmentChanged):
        _run("assign", new_session, fake, clock, seed, participant, expected=None)

    assert db.participant_row(participant).assigned_path_id == seed.path_ids[1]


def test_retry_after_a_competing_lock_gives_assignment_locked(db, new_session, fake, clock):
    seed, participant, _ = _setup(db, "assign", frozen=False)
    with pytest.raises(AssignmentNotConfirmed):
        _run(
            "assign",
            new_session,
            fake,
            clock,
            seed,
            participant,
            expected=None,
            hook=_terminate_backend_before_commit(db.engine),
        )
    db.set_path(participant, seed.path_ids[0])
    db.lock(participant)

    with pytest.raises(AssignmentLocked):
        _run("assign", new_session, fake, clock, seed, participant, expected=None)


def test_change_to_b_and_back_to_a_between_reads_is_not_detected(db, new_session, fake, clock):
    # Documented limit (DD-16): the precondition compares stored paths, not versions.
    seed = db.experiment(frozen=True)
    participant = db.participant(seed.experiment_id, seed.path_ids[0])
    db.set_path(participant, seed.path_ids[1])
    db.set_path(participant, seed.path_ids[0])

    state = service.assign_path(
        new_session(), fake, clock, participant, seed.path_ids[1], None, seed.path_ids[0]
    )

    assert state.assigned_path_id == seed.path_ids[1]


# The classifier itself.


def _dbapi_error(orig: Exception, *, invalidated: bool = False) -> DBAPIError:
    error = OperationalError("stmt", {}, orig)
    error.connection_invalidated = invalidated
    return error


@pytest.mark.parametrize(
    ("orig", "invalidated", "confirmed"),
    [
        (pg_errors.SerializationFailure("x"), False, True),
        (pg_errors.ForeignKeyViolation("x"), False, True),
        (pg_errors.LockNotAvailable("x"), False, True),
        (pg_errors.AdminShutdown("x"), False, False),
        (pg_errors.CrashShutdown("x"), False, False),
        (pg_errors.ConnectionFailure("x"), False, False),
        (pg_errors.ConnectionDoesNotExist("x"), False, False),
        (psycopg.OperationalError("server closed the connection"), False, False),
        (pg_errors.SerializationFailure("x"), True, False),
    ],
)
def test_only_a_server_raised_error_is_a_confirmed_rollback(orig, invalidated, confirmed):
    assert is_confirmed_rollback(_dbapi_error(orig, invalidated=invalidated)) is confirmed


@pytest.mark.parametrize(
    "raised",
    [
        TimeoutError("timed out waiting for the COMMIT reply"),
        ConnectionResetError("connection reset by peer"),
        psycopg.InterfaceError("the connection is closed"),
        psycopg.OperationalError("consuming input failed: timeout expired"),
    ],
    ids=["timeout", "reset", "interface", "operational-timeout"],
)
@pytest.mark.parametrize("op", OPERATIONS)
def test_client_side_failure_while_committing_is_unknown_never_not_saved(
    db, new_session, fake, clock, monkeypatch, op, raised
):
    # The error comes from the client library or the socket, not from the server, so the
    # COMMIT may or may not have been applied. It must never become ASSIGNMENT_NOT_SAVED
    # or an unclassified server error.
    seed, participant, _ = _setup(db, op, frozen=False)
    original = db.engine.dialect.do_commit

    def commit_then_fail(dbapi_connection):
        original(dbapi_connection)
        raise raised

    monkeypatch.setattr(db.engine.dialect, "do_commit", commit_then_fail)
    with pytest.raises(AssignmentNotConfirmed):
        _run(op, new_session, fake, clock, seed, participant)
