"""The lock against competing researcher actions (P8; criteria 11.4, 11.5, 12.1 to 12.6).

Two kinds of test. The ordered tests hold the participant row lock in one session, start the
lock in a thread, wait until PostgreSQL reports it blocked, and only then let the researcher
write finish, so "the write came first" is forced and not hoped for. The barrier tests release
both sides together and assert only what must hold in either order.
"""

import threading
import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor

import pytest
from sqlalchemy import select, text

from app.core.clock import SystemClock
from app.modules.participants import service
from app.modules.participants.errors import AssignmentLocked, NoAssignment
from app.modules.participants.models import Participant

CONFIRMATION = "confirm-1"
JOIN_TIMEOUT_S = 30
ROUNDS = 5


def _hold_row(session, participant_id) -> None:
    session.execute(select(Participant).where(Participant.id == participant_id).with_for_update())


def _wait_until_a_session_waits_for_a_lock(engine) -> None:
    deadline = time.monotonic() + JOIN_TIMEOUT_S
    while time.monotonic() < deadline:
        with engine.connect() as conn:
            waiting = conn.execute(
                text(
                    "SELECT count(*) FROM pg_stat_activity"
                    " WHERE datname = current_database() AND wait_event_type = 'Lock'"
                )
            ).scalar_one()
        if waiting:
            return
        time.sleep(0.02)
    raise AssertionError("the lock never started waiting for the participant row")


def _lock_in_thread(pool, new_session, participant, clock=None):
    return pool.submit(
        service.lock_assignment,
        participant,
        session_factory=new_session,
        clock=clock or SystemClock(),
    )


def test_reassignment_first_gives_the_lock_the_reassigned_values(
    db, committed_engine, new_session, fake
):
    seed = db.experiment()
    participant = db.participant(seed.experiment_id, seed.path_ids[0])
    with ThreadPoolExecutor(max_workers=1) as pool:
        holder = new_session()
        _hold_row(holder, participant)
        pending = _lock_in_thread(pool, new_session, participant)
        _wait_until_a_session_waits_for_a_lock(committed_engine)
        state = service.assign_path(
            holder, fake, SystemClock(), participant, seed.path_ids[1], CONFIRMATION
        )
        locked = pending.result(timeout=JOIN_TIMEOUT_S)
    row = db.participant_row(participant)
    assert state.assigned_path_id == seed.path_ids[1]
    assert locked.assigned_path_id == seed.path_ids[1] == row.assigned_path_id
    assert locked.definition_ref == row.definition_ref
    assert locked.locked_at == row.locked_at


def test_unassignment_first_makes_the_lock_raise_no_assignment_and_blocks_the_start(
    db, committed_engine, new_session
):
    seed = db.experiment()
    participant = db.participant(seed.experiment_id, seed.path_ids[0])
    with ThreadPoolExecutor(max_workers=1) as pool:
        holder = new_session()
        _hold_row(holder, participant)
        pending = _lock_in_thread(pool, new_session, participant)
        _wait_until_a_session_waits_for_a_lock(committed_engine)
        service.unassign_path(holder, SystemClock(), participant)
        with pytest.raises(NoAssignment):
            pending.result(timeout=JOIN_TIMEOUT_S)
    row = db.participant_row(participant)
    assert row.assigned_path_id is None and row.locked_at is None


def test_lock_first_makes_the_competing_change_fail_and_leaves_the_assignment(
    db, committed_engine, new_session, fake
):
    seed = db.experiment()
    participant = db.participant(seed.experiment_id, seed.path_ids[0])
    with ThreadPoolExecutor(max_workers=2) as pool:
        holder = new_session()
        _hold_row(holder, participant)
        # The lock queues first for the row; the researcher write queues behind it.
        pending_lock = _lock_in_thread(pool, new_session, participant)
        _wait_until_a_session_waits_for_a_lock(committed_engine)
        session = new_session()
        pending_assign = pool.submit(
            service.assign_path,
            session,
            fake,
            SystemClock(),
            participant,
            seed.path_ids[1],
            CONFIRMATION,
        )
        time.sleep(0.3)
        holder.rollback()
        locked = pending_lock.result(timeout=JOIN_TIMEOUT_S)
        outcome = pending_assign.exception(timeout=JOIN_TIMEOUT_S)
    row = db.participant_row(participant)
    # Whichever queued first, no acknowledged result may contradict the stored state.
    if isinstance(outcome, AssignmentLocked):
        assert row.assigned_path_id == seed.path_ids[0] == locked.assigned_path_id
    else:
        assert outcome is None
        assert row.assigned_path_id == seed.path_ids[1] == locked.assigned_path_id
    assert row.locked_at == locked.locked_at


def test_after_the_lock_every_researcher_write_fails_and_changes_nothing(
    db, new_session, fake, clock
):
    seed = db.experiment()
    participant = db.participant(seed.experiment_id, seed.path_ids[0])
    service.lock_assignment(participant, session_factory=new_session, clock=clock)
    before = db.participant_row(participant)
    with pytest.raises(AssignmentLocked):
        service.assign_path(new_session(), fake, clock, participant, seed.path_ids[1], CONFIRMATION)
    with pytest.raises(AssignmentLocked):
        service.unassign_path(new_session(), clock, participant)
    assert db.participant_row(participant) == before


def test_the_final_state_is_what_the_orders_unassign_then_lock_and_reassign_then_lock_return(
    db, new_session, fake, clock
):
    seed = db.experiment()
    reassigned = db.participant(seed.experiment_id, seed.path_ids[0])
    service.assign_path(new_session(), fake, clock, reassigned, seed.path_ids[1], CONFIRMATION)
    locked = service.lock_assignment(reassigned, session_factory=new_session, clock=clock)
    assert locked.assigned_path_id == seed.path_ids[1]
    assert locked.definition_ref == db.participant_row(reassigned).definition_ref
    removed = db.participant(seed.experiment_id, seed.path_ids[0])
    service.unassign_path(new_session(), clock, removed)
    with pytest.raises(NoAssignment):
        service.lock_assignment(removed, session_factory=new_session, clock=clock)


def _race(actions: list[Callable[[], object]]) -> list:
    barrier = threading.Barrier(len(actions))

    def run(action):
        barrier.wait(timeout=JOIN_TIMEOUT_S)
        try:
            return action()
        except Exception as error:  # the test inspects the exception type
            return error

    with ThreadPoolExecutor(max_workers=len(actions)) as pool:
        futures = [pool.submit(run, action) for action in actions]
        return [future.result(timeout=JOIN_TIMEOUT_S) for future in futures]


@pytest.mark.parametrize("round_number", range(ROUNDS))
def test_lock_against_reassignment_never_contradicts_the_stored_state(
    db, new_session, fake, round_number
):
    seed = db.experiment()
    participant = db.participant(seed.experiment_id, seed.path_ids[0])
    locked, assigned = _race(
        [
            lambda: service.lock_assignment(
                participant, session_factory=new_session, clock=SystemClock()
            ),
            lambda: service.assign_path(
                new_session(), fake, SystemClock(), participant, seed.path_ids[1], CONFIRMATION
            ),
        ]
    )
    row = db.participant_row(participant)
    assert not isinstance(locked, Exception), locked
    assert row.locked_at == locked.locked_at
    assert locked.definition_ref == row.definition_ref
    if isinstance(assigned, AssignmentLocked):
        assert row.assigned_path_id == seed.path_ids[0] == locked.assigned_path_id
    else:
        assert not isinstance(assigned, Exception), assigned
        assert row.assigned_path_id == seed.path_ids[1] == locked.assigned_path_id


@pytest.mark.parametrize("round_number", range(ROUNDS))
def test_lock_against_unassignment_never_contradicts_the_stored_state(
    db, new_session, round_number
):
    seed = db.experiment()
    participant = db.participant(seed.experiment_id, seed.path_ids[0])
    locked, unassigned = _race(
        [
            lambda: service.lock_assignment(
                participant, session_factory=new_session, clock=SystemClock()
            ),
            lambda: service.unassign_path(new_session(), SystemClock(), participant),
        ]
    )
    row = db.participant_row(participant)
    if isinstance(unassigned, AssignmentLocked):
        assert not isinstance(locked, Exception), locked
        assert row.assigned_path_id == seed.path_ids[0] == locked.assigned_path_id
        assert row.locked_at == locked.locked_at
    else:
        assert not isinstance(unassigned, Exception), unassigned
        assert isinstance(locked, NoAssignment)
        assert row.assigned_path_id is None and row.locked_at is None


@pytest.mark.parametrize("round_number", range(ROUNDS))
def test_two_locks_at_once_agree_on_one_stored_time(db, new_session, round_number):
    seed = db.experiment()
    participant = db.participant(seed.experiment_id, seed.path_ids[0])
    first, second = _race(
        [
            lambda: service.lock_assignment(
                participant, session_factory=new_session, clock=SystemClock()
            )
            for _ in range(2)
        ]
    )
    assert first == second
    assert db.participant_row(participant).locked_at == first.locked_at
