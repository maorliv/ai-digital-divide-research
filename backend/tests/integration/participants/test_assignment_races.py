"""Concurrent researcher writes with threads and a barrier (P8, criteria 12.1 and 12.5)."""

import threading
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor

import pytest

from app.core.clock import SystemClock
from app.modules.participants import service
from app.modules.participants.errors import AssignmentChanged
from tests.fakes.experiments_service import FakeCommitExperiments

CONFIRMATION = "confirm-1"
JOIN_TIMEOUT_S = 30
ROUNDS = 5


def _race(new_session, actions: list[Callable]) -> list:
    """Run each action on its own session, released together. Returns result or exception."""
    barrier = threading.Barrier(len(actions))

    def run(action):
        session = new_session()
        barrier.wait(timeout=JOIN_TIMEOUT_S)
        try:
            return action(session)
        except Exception as error:  # the test inspects the exception type
            return error

    with ThreadPoolExecutor(max_workers=len(actions)) as pool:
        futures = [pool.submit(run, action) for action in actions]
        return [future.result(timeout=JOIN_TIMEOUT_S) for future in futures]


def _assign(fake, participant, path, **kwargs):
    kwargs.setdefault("confirmation", CONFIRMATION)
    return lambda session: service.assign_path(
        session, fake, SystemClock(), participant, path, **kwargs
    )


@pytest.mark.parametrize("round_number", range(ROUNDS))
def test_two_unconditional_writes_to_one_participant_end_in_one_order(
    db, new_session, round_number
):
    seed = db.experiment()
    participant = db.participant(seed.experiment_id)
    fake = FakeCommitExperiments()

    results = _race(
        new_session,
        [
            _assign(fake, participant, seed.path_ids[0]),
            _assign(fake, participant, seed.path_ids[1]),
        ],
    )

    # Without a precondition both writes are acknowledged, one after the other. The write
    # that held the row lock last, shown by its later timestamp, is the final state.
    assert all(isinstance(r, service.ParticipantState) for r in results), results
    last = max(results, key=lambda state: state.assigned_at)
    row = db.participant_row(participant)
    assert row.assigned_path_id == last.assigned_path_id
    assert row.assigned_at == last.assigned_at
    experiment = db.experiment_row(seed.experiment_id)
    assert row.definition_ref == experiment.definition_ref


@pytest.mark.parametrize("round_number", range(ROUNDS))
def test_two_conditional_writes_have_one_winner_and_no_contradicting_acknowledgement(
    db, new_session, round_number
):
    seed = db.experiment()
    participant = db.participant(seed.experiment_id)
    fake = FakeCommitExperiments()

    results = _race(
        new_session,
        [
            _assign(fake, participant, seed.path_ids[0], expected_path_id=None),
            _assign(fake, participant, seed.path_ids[1], expected_path_id=None),
        ],
    )

    winners = [r for r in results if isinstance(r, service.ParticipantState)]
    losers = [r for r in results if isinstance(r, AssignmentChanged)]
    assert len(winners) == 1 and len(losers) == 1, results
    assert db.participant_row(participant).assigned_path_id == winners[0].assigned_path_id
    # Only the winner reached Experiments after the precondition passed.
    assert fake.commit_calls == 1


@pytest.mark.parametrize("round_number", range(ROUNDS))
def test_assign_racing_unassign_ends_in_the_state_of_the_last_applied_write(
    db, new_session, round_number
):
    seed = db.experiment(frozen=True)
    participant = db.participant(seed.experiment_id, seed.path_ids[0])
    fake = FakeCommitExperiments()

    results = _race(
        new_session,
        [
            _assign(fake, participant, seed.path_ids[1], confirmation=None),
            lambda session: service.unassign_path(session, SystemClock(), participant),
        ],
    )

    assert all(isinstance(r, service.ParticipantState) for r in results), results
    assigned, unassigned = results
    row = db.participant_row(participant)
    # Each acknowledged state is the state that write produced. The final row matches the
    # write that ran second, which is the one that observed the other's result.
    if row.assigned_path_id is None:
        assert unassigned.status == "unassigned"
    else:
        assert row.assigned_path_id == assigned.assigned_path_id == seed.path_ids[1]
    assert (row.assigned_path_id is None) == (row.definition_ref is None)


@pytest.mark.parametrize("round_number", range(ROUNDS))
def test_two_participants_of_one_experiment_serialize_on_the_experiment_row(
    db, new_session, round_number
):
    seed = db.experiment()
    first = db.participant(seed.experiment_id)
    second = db.participant(seed.experiment_id)
    fake = FakeCommitExperiments()

    results = _race(
        new_session,
        [_assign(fake, first, seed.path_ids[0]), _assign(fake, second, seed.path_ids[1])],
    )

    # No deadlock or serialization failure: both are acknowledged.
    assert all(isinstance(r, service.ParticipantState) for r in results), results
    experiment = db.experiment_row(seed.experiment_id)
    assert experiment.frozen_at is not None
    refs = {db.participant_row(p).definition_ref for p in (first, second)}
    # One freeze: both participants hold the single reference of the experiment.
    assert refs == {experiment.definition_ref}
    assert db.participant_row(first).assigned_path_id == seed.path_ids[0]
    assert db.participant_row(second).assigned_path_id == seed.path_ids[1]


def test_many_participants_of_one_experiment_do_not_deadlock(db, new_session):
    seed = db.experiment(paths=3)
    participants = [db.participant(seed.experiment_id) for _ in range(6)]
    fake = FakeCommitExperiments()

    results = _race(
        new_session,
        [_assign(fake, p, seed.path_ids[index % 3]) for index, p in enumerate(participants)],
    )

    assert all(isinstance(r, service.ParticipantState) for r in results), results
    experiment = db.experiment_row(seed.experiment_id)
    assert {db.participant_row(p).definition_ref for p in participants} == {
        experiment.definition_ref
    }
