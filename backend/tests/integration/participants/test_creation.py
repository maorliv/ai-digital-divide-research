"""Creation with a request identifier, replay safety and the optional assignment (S02-B03).

Real PostgreSQL. Every check of stored state reads from a new connection. The fake Experiments
service counts its calls so that "a replay never reaches Experiments" is asserted, not assumed.
"""

import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor

import psycopg
import pytest
from psycopg import errors as pg_errors
from sqlalchemy import event, text

from app.modules.experiments import errors as experiments_errors
from app.modules.experiments.errors import ExperimentNotFound
from app.modules.participants import service
from app.modules.participants.codes import insert_with_code
from app.modules.participants.errors import (
    CreationNotConfirmed,
    CreationNotSaved,
    RequestIdMismatch,
)
from tests.integration.participants.conftest import BASE, NOW

CONFIRMATION = "confirm-1"
JOIN_TIMEOUT_S = 30
ROUNDS = 5


def _create(new_session, fake, clock, experiment_id, request_id=None, path_id=None, **kwargs):
    kwargs.setdefault("confirmation", CONFIRMATION if path_id else None)
    return service.create_participant(
        new_session(), fake, clock, experiment_id, request_id or uuid.uuid4(), path_id, **kwargs
    )


def _rows(db, experiment_id):
    with db.engine.connect() as conn:
        return conn.execute(
            text("SELECT * FROM participants WHERE experiment_id = :e ORDER BY created_at, id"),
            {"e": experiment_id},
        ).all()


def _body(seed, path=None, request_id=None, confirmation=CONFIRMATION):
    body = {"request_id": str(request_id or uuid.uuid4())}
    if path is not None:
        body["path_id"] = str(path)
        body["confirmation"] = confirmation
    return body


# Batch 3.1: creation with the experiment-scoped request identifier


def test_creation_without_a_path_stores_one_unassigned_row_and_calls_no_experiments(
    db, new_session, fake, clock
):
    seed = db.experiment()

    result = _create(new_session, fake, clock, seed.experiment_id)

    assert result.replayed is False
    assert result.assignment == service.AssignmentStep("none")
    [row] = _rows(db, seed.experiment_id)
    assert row.id == result.participant_id and row.code == result.code
    assert row.assigned_path_id is None and row.definition_ref is None and row.locked_at is None
    assert row.creation_requested_path_id is None
    assert fake.commit_calls == 0 and fake.preview_calls == 0
    assert db.experiment_row(seed.experiment_id).frozen_at is None


def test_a_frozen_experiment_still_accepts_creation(db, new_session, fake, clock):
    seed = db.experiment(frozen=True)
    before = db.experiment_row(seed.experiment_id)

    result = _create(new_session, fake, clock, seed.experiment_id)

    assert result.replayed is False
    assert len(_rows(db, seed.experiment_id)) == 1
    assert db.experiment_row(seed.experiment_id) == before


def test_unknown_experiment_is_not_found_and_persists_nothing(db, new_session, fake, clock):
    missing = uuid.uuid4()

    with pytest.raises(ExperimentNotFound):
        _create(new_session, fake, clock, missing)

    assert _rows(db, missing) == []
    assert fake.commit_calls == 0 and fake.preview_calls == 0


def test_replay_with_the_same_path_returns_the_row_and_runs_no_assignment(
    db, new_session, fake, clock
):
    seed = db.experiment()
    request_id = uuid.uuid4()
    first = _create(new_session, fake, clock, seed.experiment_id, request_id, seed.path_ids[0])
    assert fake.commit_calls == 1
    before = db.participant_row(first.participant_id)

    again = _create(new_session, fake, clock, seed.experiment_id, request_id, seed.path_ids[0])

    assert again.replayed is True and again.assignment is None
    assert (again.participant_id, again.code) == (first.participant_id, first.code)
    assert again.state.status == "assigned"
    assert fake.commit_calls == 1 and fake.preview_calls == 0
    assert db.participant_row(first.participant_id) == before
    assert len(_rows(db, seed.experiment_id)) == 1


def _reassign(db, seed, participant_id):
    db.set_path(participant_id, seed.path_ids[1])


def _unassign(db, seed, participant_id):
    db.set_path(participant_id, None)


def _lock(db, seed, participant_id):
    db.lock(participant_id)


@pytest.mark.parametrize(
    ("change", "status"),
    [(_reassign, "assigned"), (_unassign, "unassigned"), (_lock, "locked")],
    ids=["reassigned", "unassigned", "locked"],
)
def test_replay_after_a_later_change_returns_current_state_and_touches_nothing(
    db, new_session, fake, clock, change, status
):
    seed = db.experiment()
    request_id = uuid.uuid4()
    first = _create(new_session, fake, clock, seed.experiment_id, request_id, seed.path_ids[0])
    change(db, seed, first.participant_id)
    before = db.participant_row(first.participant_id)
    experiment_before = db.experiment_row(seed.experiment_id)
    calls = (fake.commit_calls, fake.preview_calls)

    again = _create(new_session, fake, clock, seed.experiment_id, request_id, seed.path_ids[0])

    assert again.replayed is True
    assert again.state.status == status
    assert again.state.assigned_path_id == before.assigned_path_id
    assert (fake.commit_calls, fake.preview_calls) == calls
    assert db.participant_row(first.participant_id) == before
    assert db.experiment_row(seed.experiment_id) == experiment_before


@pytest.mark.parametrize(
    ("first_path", "second_path"), [(0, 1), (0, None), (None, 0)], ids=["other", "null", "added"]
)
def test_same_identifier_with_another_path_is_a_mismatch_and_writes_nothing(
    db, new_session, fake, clock, first_path, second_path
):
    seed = db.experiment()

    def pick(index):
        return None if index is None else seed.path_ids[index]

    request_id = uuid.uuid4()
    first = _create(new_session, fake, clock, seed.experiment_id, request_id, pick(first_path))
    before = db.participant_row(first.participant_id)
    calls = fake.commit_calls

    with pytest.raises(RequestIdMismatch):
        _create(new_session, fake, clock, seed.experiment_id, request_id, pick(second_path))

    assert fake.commit_calls == calls
    assert db.participant_row(first.participant_id) == before
    assert len(_rows(db, seed.experiment_id)) == 1


def test_the_same_identifier_in_another_experiment_is_an_unrelated_request(
    db, new_session, fake, clock
):
    first, second = db.experiment(), db.experiment()
    request_id = uuid.uuid4()

    one = _create(new_session, fake, clock, first.experiment_id, request_id)
    two = _create(new_session, fake, clock, second.experiment_id, request_id)

    assert two.replayed is False
    assert one.participant_id != two.participant_id
    assert len(_rows(db, first.experiment_id)) == len(_rows(db, second.experiment_id)) == 1


@pytest.mark.parametrize("round_number", range(ROUNDS))
def test_concurrent_duplicates_create_one_row_and_both_receive_it(
    db, new_session, fake, clock, round_number
):
    seed = db.experiment()
    request_id = uuid.uuid4()
    barrier = threading.Barrier(2)

    def run(_):
        session = new_session()
        barrier.wait(timeout=JOIN_TIMEOUT_S)
        return service.create_participant(
            session, fake, clock, seed.experiment_id, request_id, None
        )

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = [f.result(timeout=JOIN_TIMEOUT_S) for f in [pool.submit(run, i) for i in "ab"]]

    assert sorted(r.replayed for r in results) == [False, True]
    assert len({(r.participant_id, r.code) for r in results}) == 1
    [row] = _rows(db, seed.experiment_id)
    assert row.id == results[0].participant_id


def _wait_until_insert_blocked(engine, timeout=10.0):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        with engine.connect() as conn:
            waiting = conn.execute(
                text(
                    "SELECT count(*) FROM pg_stat_activity WHERE wait_event_type = 'Lock'"
                    " AND query ILIKE 'INSERT INTO participants%'"
                )
            ).scalar_one()
        if waiting:
            return
        time.sleep(0.05)
    raise AssertionError("the second insert never waited on the first")


def _winner_holding_the_key(db, new_session, experiment_id, request_id):
    """An uncommitted insert of the unique key, as the winner of a race holds it."""
    winner = new_session()
    insert_with_code(
        winner,
        {
            "id": uuid.uuid4(),
            "experiment_id": experiment_id,
            "creation_request_id": request_id,
            "creation_requested_path_id": None,
            "created_at": NOW,
            "updated_at": NOW,
        },
    )
    return winner


def test_a_forced_rollback_of_the_winner_lets_the_other_request_create_the_row(
    db, new_session, fake, clock
):
    seed = db.experiment()
    request_id = uuid.uuid4()
    winner = _winner_holding_the_key(db, new_session, seed.experiment_id, request_id)

    with ThreadPoolExecutor(max_workers=1) as pool:
        waiting = pool.submit(_create, new_session, fake, clock, seed.experiment_id, request_id)
        _wait_until_insert_blocked(db.engine)
        winner.rollback()
        result = waiting.result(timeout=JOIN_TIMEOUT_S)

    assert result.replayed is False
    [row] = _rows(db, seed.experiment_id)
    assert row.id == result.participant_id


def test_a_committed_winner_makes_the_waiting_request_a_replay(db, new_session, fake, clock):
    seed = db.experiment()
    request_id = uuid.uuid4()
    winner = _winner_holding_the_key(db, new_session, seed.experiment_id, request_id)

    with ThreadPoolExecutor(max_workers=1) as pool:
        waiting = pool.submit(_create, new_session, fake, clock, seed.experiment_id, request_id)
        _wait_until_insert_blocked(db.engine)
        winner.commit()
        result = waiting.result(timeout=JOIN_TIMEOUT_S)

    assert result.replayed is True
    assert len(_rows(db, seed.experiment_id)) == 1


# Uncertain and refused creation commits (P3, P19, P22)


def _terminate_backend_before_commit(engine, when=lambda: True):
    def attach(session):
        @event.listens_for(session, "before_commit")
        def kill(_session):
            if not when():
                return
            pid = _session.execute(text("SELECT pg_backend_pid()")).scalar_one()
            with engine.connect() as admin:
                admin.execute(text("SELECT pg_terminate_backend(:p)"), {"p": pid})
                admin.commit()

    return attach


def _lose_reply_after_commit(monkeypatch, engine, on_commit_number=1):
    original = engine.dialect.do_commit
    seen = []

    def commit_then_lose_reply(dbapi_connection):
        original(dbapi_connection)
        seen.append(1)
        if len(seen) == on_commit_number:
            raise psycopg.OperationalError("consuming input failed: server closed the connection")

    monkeypatch.setattr(engine.dialect, "do_commit", commit_then_lose_reply)


def test_a_commit_that_never_reached_the_server_stores_nothing_and_a_retry_creates(
    db, new_session, fake, clock
):
    seed = db.experiment()
    request_id = uuid.uuid4()
    session = new_session()
    _terminate_backend_before_commit(db.engine)(session)

    with pytest.raises(CreationNotConfirmed):
        service.create_participant(
            session, fake, clock, seed.experiment_id, request_id, seed.path_ids[0], CONFIRMATION
        )

    assert _rows(db, seed.experiment_id) == []
    assert fake.commit_calls == 0  # no assignment step starts after an unknown creation

    retry = _create(new_session, fake, clock, seed.experiment_id, request_id, seed.path_ids[0])
    assert retry.replayed is False and retry.assignment.outcome == "assigned"
    assert len(_rows(db, seed.experiment_id)) == 1


def test_a_lost_commit_reply_stores_one_row_and_a_retry_replays_without_assigning(
    db, new_session, fake, clock, monkeypatch
):
    seed = db.experiment()
    request_id = uuid.uuid4()
    _lose_reply_after_commit(monkeypatch, db.engine)

    with pytest.raises(CreationNotConfirmed):
        _create(new_session, fake, clock, seed.experiment_id, request_id, seed.path_ids[0])
    monkeypatch.undo()

    [stored] = _rows(db, seed.experiment_id)
    assert fake.commit_calls == 0
    retry = _create(new_session, fake, clock, seed.experiment_id, request_id, seed.path_ids[0])
    assert retry.replayed is True and retry.assignment is None
    assert (retry.participant_id, retry.code) == (stored.id, stored.code)
    assert fake.commit_calls == 0
    assert db.participant_row(stored.id).assigned_path_id is None
    assert len(_rows(db, seed.experiment_id)) == 1


def test_a_server_rejected_creation_commit_is_not_saved_and_stores_nothing(
    db, new_session, fake, clock, monkeypatch
):
    seed = db.experiment()
    original_rollback = db.engine.dialect.do_rollback

    def server_refuses_commit(dbapi_connection):
        original_rollback(dbapi_connection)
        raise pg_errors.SerializationFailure("could not serialize access")

    monkeypatch.setattr(db.engine.dialect, "do_commit", server_refuses_commit)

    with pytest.raises(CreationNotSaved):
        _create(new_session, fake, clock, seed.experiment_id, None, seed.path_ids[0])
    monkeypatch.undo()

    assert _rows(db, seed.experiment_id) == []
    assert fake.commit_calls == 0


def test_creation_over_http_reports_each_outcome_with_its_status(db, client, fake, monkeypatch):
    seed = db.experiment()
    url = f"{BASE}/experiments/{seed.experiment_id}/participants"
    body = {"request_id": str(uuid.uuid4())}

    created = client.post(url, json=body)
    assert created.status_code == 201
    payload = created.json()
    assert payload["creation"] == "created" and payload["replayed"] is False
    assert payload["assignment"] == {"outcome": "none", "code": None, "reason_code": None}
    assert payload["observed_state"]["status"] == "unassigned"

    replay = client.post(url, json=body)
    assert replay.status_code == 200
    assert replay.json()["replayed"] is True and replay.json()["assignment"] is None
    assert replay.json()["participant_id"] == payload["participant_id"]

    mismatch = client.post(url, json={**body, "path_id": str(seed.path_ids[0])})
    assert mismatch.status_code == 409
    assert mismatch.json() == {"detail": {"code": "REQUEST_ID_MISMATCH"}}

    missing = client.post(f"{BASE}/experiments/{uuid.uuid4()}/participants", json=body)
    assert missing.status_code == 404
    assert missing.json() == {"detail": {"code": "EXPERIMENT_NOT_FOUND"}}

    assert client.post(url, json={"request_id": "not-a-uuid"}).status_code == 422
    assert client.post(url, json={}).status_code == 422

    _lose_reply_after_commit(monkeypatch, db.engine)
    unknown = client.post(url, json={"request_id": str(uuid.uuid4())})
    assert unknown.status_code == 503
    assert unknown.json() == {"detail": {"code": "CREATION_NOT_CONFIRMED"}}
    assert fake.commit_calls == 0


# Batch 3.2: the optional assignment step of a combined creation


def test_a_combined_creation_assigns_and_reports_both_outcomes(db, new_session, fake, clock):
    seed = db.experiment()

    result = _create(new_session, fake, clock, seed.experiment_id, None, seed.path_ids[0])

    assert result.replayed is False
    assert result.assignment == service.AssignmentStep("assigned")
    assert result.state.status == "assigned"
    row = db.participant_row(result.participant_id)
    assert row.assigned_path_id == seed.path_ids[0]
    assert row.creation_requested_path_id == seed.path_ids[0]
    experiment = db.experiment_row(seed.experiment_id)
    assert experiment.frozen_at is not None and row.definition_ref == experiment.definition_ref


def test_a_rejected_commit_keeps_the_participant_and_reports_refused(db, client, fake):
    seed = db.experiment()
    fake.reject = experiments_errors.PathNotAssignable("PATH_HAS_NO_ACTIVITIES")

    response = client.post(
        f"{BASE}/experiments/{seed.experiment_id}/participants", json=_body(seed, seed.path_ids[0])
    )

    assert response.status_code == 201
    payload = response.json()
    assert payload["creation"] == "created" and payload["code"]
    assert payload["assignment"] == {
        "outcome": "refused",
        "code": "PATH_NOT_ASSIGNABLE",
        "reason_code": "PATH_HAS_NO_ACTIVITIES",
    }
    assert payload["observed_state"]["status"] == "unassigned"
    [row] = _rows(db, seed.experiment_id)
    assert str(row.id) == payload["participant_id"] and row.code == payload["code"]
    assert row.assigned_path_id is None
    assert db.experiment_row(seed.experiment_id).frozen_at is None


def test_a_forced_write_failure_is_refused_as_not_saved_and_keeps_the_participant(
    db, new_session, fake, clock
):
    seed = db.experiment()
    fake.after_commit_call = lambda session: session.execute(text("SELECT 1 / 0"))

    result = _create(new_session, fake, clock, seed.experiment_id, None, seed.path_ids[0])

    assert result.assignment == service.AssignmentStep("refused", "ASSIGNMENT_NOT_SAVED")
    [row] = _rows(db, seed.experiment_id)
    assert row.id == result.participant_id and row.assigned_path_id is None
    assert db.experiment_row(seed.experiment_id).frozen_at is None


def test_an_unconfirmed_assignment_commit_never_loses_the_confirmed_creation(
    db, new_session, fake, clock
):
    seed = db.experiment()
    session = new_session()
    # The first commit is the creation; the kill applies to the assignment transaction.
    _terminate_backend_before_commit(db.engine, when=lambda: fake.commit_calls == 1)(session)

    result = service.create_participant(
        session, fake, clock, seed.experiment_id, uuid.uuid4(), seed.path_ids[0], CONFIRMATION
    )

    assert result.assignment.outcome == "unknown"
    assert result.assignment.code == "ASSIGNMENT_NOT_CONFIRMED"
    [row] = _rows(db, seed.experiment_id)
    assert row.id == result.participant_id and row.code == result.code
    assert row.assigned_path_id is None
    assert db.experiment_row(seed.experiment_id).frozen_at is None


def test_a_lost_assignment_commit_reply_stores_assignment_and_freeze_together(
    db, new_session, fake, clock, monkeypatch
):
    seed = db.experiment()
    _lose_reply_after_commit(monkeypatch, db.engine, on_commit_number=2)

    result = _create(new_session, fake, clock, seed.experiment_id, None, seed.path_ids[0])
    monkeypatch.undo()

    assert result.assignment.outcome == "unknown"
    [row] = _rows(db, seed.experiment_id)
    experiment = db.experiment_row(seed.experiment_id)
    assert row.assigned_path_id == seed.path_ids[0]
    assert row.definition_ref == experiment.definition_ref and experiment.frozen_at is not None


def _between_the_two_transactions(monkeypatch, action):
    """Run `action(participant_id)` after the creation commit and before the assignment."""
    original = service.assign_path

    def interleaved(db, experiments, clock, participant_id, *args, **kwargs):
        action(participant_id)
        return original(db, experiments, clock, participant_id, *args, **kwargs)

    monkeypatch.setattr(service, "assign_path", interleaved)


def test_another_sessions_different_assignment_in_between_is_kept(
    db, new_session, fake, clock, monkeypatch
):
    seed = db.experiment()
    _between_the_two_transactions(monkeypatch, lambda p: db.set_path(p, seed.path_ids[1]))

    result = _create(new_session, fake, clock, seed.experiment_id, None, seed.path_ids[0])

    assert result.assignment == service.AssignmentStep("refused", "ASSIGNMENT_CHANGED")
    assert result.state.assigned_path_id == seed.path_ids[1]
    [row] = _rows(db, seed.experiment_id)
    assert row.id == result.participant_id and row.assigned_path_id == seed.path_ids[1]
    assert fake.commit_calls == 0


def test_a_lock_in_between_is_kept_and_refuses_the_assignment(
    db, new_session, fake, clock, monkeypatch
):
    seed = db.experiment()

    def assign_then_lock(participant_id):
        db.set_path(participant_id, seed.path_ids[1])
        db.lock(participant_id)

    _between_the_two_transactions(monkeypatch, assign_then_lock)

    result = _create(new_session, fake, clock, seed.experiment_id, None, seed.path_ids[0])

    assert result.assignment == service.AssignmentStep("refused", "ASSIGNMENT_LOCKED")
    assert result.state.status == "locked"
    [row] = _rows(db, seed.experiment_id)
    assert row.assigned_path_id == seed.path_ids[1] and row.locked_at == NOW
    assert fake.commit_calls == 0


def test_the_same_path_in_between_is_assigned_without_a_write(
    db, new_session, fake, clock, monkeypatch
):
    seed = db.experiment()
    reference = uuid.uuid4()

    def assign_same(participant_id):
        with db.engine.begin() as conn:
            conn.execute(
                text(
                    "UPDATE participants SET assigned_path_id = :p, definition_ref = :r,"
                    " assigned_at = :n WHERE id = :i"
                ),
                {"p": seed.path_ids[0], "r": reference, "n": NOW, "i": participant_id},
            )

    _between_the_two_transactions(monkeypatch, assign_same)

    result = _create(new_session, fake, clock, seed.experiment_id, None, seed.path_ids[0])

    assert result.assignment == service.AssignmentStep("assigned")
    [row] = _rows(db, seed.experiment_id)
    assert row.definition_ref == reference
    assert fake.commit_calls == 0


def test_assign_then_unassign_in_between_proceeds_as_a_new_assignment(
    db, new_session, fake, clock, monkeypatch
):
    seed = db.experiment()

    def assign_then_unassign(participant_id):
        db.set_path(participant_id, seed.path_ids[1])
        db.set_path(participant_id, None)

    _between_the_two_transactions(monkeypatch, assign_then_unassign)

    result = _create(new_session, fake, clock, seed.experiment_id, None, seed.path_ids[0])

    assert result.assignment == service.AssignmentStep("assigned")
    [row] = _rows(db, seed.experiment_id)
    assert row.assigned_path_id == seed.path_ids[0]
    assert fake.commit_calls == 1


def test_a_replay_after_a_refused_assignment_does_not_retry_it(db, new_session, fake, clock):
    seed = db.experiment()
    request_id = uuid.uuid4()
    fake.reject = experiments_errors.ConfirmationStale()
    first = _create(new_session, fake, clock, seed.experiment_id, request_id, seed.path_ids[0])
    assert first.assignment.code == "CONFIRMATION_STALE"
    fake.reject = None

    again = _create(new_session, fake, clock, seed.experiment_id, request_id, seed.path_ids[0])

    assert again.replayed is True and again.assignment is None
    assert db.participant_row(first.participant_id).assigned_path_id is None
    assert fake.commit_calls == 1
