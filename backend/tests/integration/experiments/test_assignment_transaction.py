"""Transaction boundary (5.3) and concurrency (5.4) of `commit_assignment` on real PostgreSQL.

A small `participants` stand-in plays the caller: it locks its participant row, calls
`commit_assignment` with its own Session, writes an assignment row and commits.
"""

import threading
import time
import uuid
from dataclasses import dataclass

import psycopg
import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from app.core.clock import SystemClock
from app.modules.experiments import authoring
from app.modules.experiments.assignment import (
    check_path_assignable,
    commit_assignment,
    get_assignment_preview,
)
from app.modules.experiments.definition import read_definition
from app.modules.experiments.errors import ConfirmationStale, ExperimentFrozen
from tests.integration.experiments.test_assignment_preview import _path, _setup

HARNESS_DDL = (
    "CREATE TABLE harness_participants (id uuid PRIMARY KEY)",
    # Deferred, so a missing participant is reported by the database at COMMIT.
    "CREATE TABLE harness_assignments (participant_id uuid NOT NULL"
    " REFERENCES harness_participants (id) DEFERRABLE INITIALLY DEFERRED,"
    " path_id uuid NOT NULL, definition_ref uuid NOT NULL)",
)


@dataclass
class Scenario:
    engine: object
    experiment: str
    path: str
    other_path: str
    conditions: dict


@pytest.fixture
def scenario(committed_engine, committed_client_factory) -> Scenario:
    client = committed_client_factory()
    experiment, complete, _, conditions = _setup(client)
    path = _path(
        client, experiment, "a", [{"task_variant_id": complete, "condition_id": conditions["ai"]}]
    )
    other = _path(
        client,
        experiment,
        "b",
        [{"task_variant_id": complete, "condition_id": conditions["no_ai"]}],
    )
    with committed_engine.begin() as conn:
        for ddl in HARNESS_DDL:
            conn.execute(text(ddl))
    return Scenario(committed_engine, experiment, path, other, conditions)


def new_participant(s: Scenario) -> uuid.UUID:
    """A separately committed participant, as the creation step of `participants` does."""
    participant = uuid.uuid4()
    with s.engine.begin() as conn:
        conn.execute(text("INSERT INTO harness_participants VALUES (:i)"), {"i": participant})
    return participant


def confirmation(s: Scenario) -> str:
    with Session(s.engine) as session:
        return get_assignment_preview(session, s.experiment).confirmation


def stored(s: Scenario):
    """What a brand new session sees: the freeze and the assignment rows together."""
    with Session(s.engine) as session:
        row = session.execute(
            text("SELECT frozen_at, definition_ref FROM experiments WHERE id = :i"),
            {"i": s.experiment},
        ).one()
        assignments = session.execute(
            text("SELECT participant_id, path_id, definition_ref FROM harness_assignments")
        ).all()
        participants = session.execute(text("SELECT count(*) FROM harness_participants")).scalar()
    return row.frozen_at, row.definition_ref, assignments, participants


class Harness:
    """The `participants` transaction, split into steps so a test can stop between them."""

    def __init__(self, s: Scenario, participant: uuid.UUID, *, confirm: str | None):
        self.s = s
        self.participant = participant
        self.session = Session(s.engine)
        self.session.execute(
            text("SELECT id FROM harness_participants WHERE id = :i FOR UPDATE"),
            {"i": participant},
        )
        self.result = commit_assignment(
            self.session,
            expected_experiment_id=uuid.UUID(s.experiment),
            path_id=uuid.UUID(s.path),
            confirmation=confirm,
            clock=SystemClock(),
        )

    def write_assignment(self, *, participant: uuid.UUID | None = None) -> None:
        self.session.execute(
            text("INSERT INTO harness_assignments VALUES (:p, :path, :ref)"),
            {
                "p": participant or self.participant,
                "path": self.s.path,
                "ref": self.result.definition_ref,
            },
        )

    def finish(self) -> None:
        self.session.close()


def run_to_commit(s: Scenario, participant: uuid.UUID, confirm: str | None) -> str:
    h = Harness(s, participant, confirm=confirm)
    try:
        h.write_assignment()
        h.session.commit()
    finally:
        h.finish()
    return "committed"


def test_freeze_and_assignment_become_visible_together_only_at_commit(scenario):
    participant = new_participant(scenario)
    h = Harness(scenario, participant, confirm=confirmation(scenario))
    try:
        h.write_assignment()
        assert stored(scenario)[:3] == (None, None, [])
        h.session.commit()
    finally:
        h.finish()

    frozen_at, ref, assignments, _ = stored(scenario)
    assert frozen_at is not None
    assert [tuple(a) for a in assignments] == [(participant, uuid.UUID(scenario.path), ref)]


def _fail_in_assignment_write(h: Harness) -> None:
    h.write_assignment()
    raise RuntimeError("forced error in the assignment write")


def _fail_at_commit(h: Harness) -> None:
    # The deferred foreign key makes the database reject the transaction at COMMIT.
    h.write_assignment(participant=uuid.uuid4())
    h.session.commit()


@pytest.mark.parametrize("failure", [_fail_in_assignment_write, _fail_at_commit])
@pytest.mark.parametrize("already_frozen", [False, True])
def test_confirmed_rollback_leaves_the_freeze_state_as_it_was(scenario, failure, already_frozen):
    first_ref = None
    if already_frozen:
        run_to_commit(scenario, new_participant(scenario), confirmation(scenario))
        first_ref = stored(scenario)[1]
    before = stored(scenario)
    participant = new_participant(scenario)

    h = Harness(scenario, participant, confirm=confirmation(scenario))
    try:
        with pytest.raises((RuntimeError, DBAPIError)):
            failure(h)
        h.session.rollback()
    finally:
        h.finish()

    frozen_at, ref, assignments, participants = stored(scenario)
    assert (frozen_at is not None) is already_frozen
    assert ref == first_ref
    assert assignments == before[2]
    # The separately committed participant survives the failure.
    assert participants == before[3] + 1


def _terminate_own_backend(session: Session) -> None:
    pid = session.execute(text("SELECT pg_backend_pid()")).scalar_one()
    with Session(session.get_bind()) as other:
        other.execute(text("SELECT pg_terminate_backend(:p)"), {"p": pid})
        other.commit()
    time.sleep(0.2)


def _answer_lost_after_server_commit(session: Session) -> None:
    """The server commits, then the connection is reported lost to the caller."""
    dbapi = session.connection().connection.dbapi_connection
    real_commit = dbapi.commit

    def commit_then_lose_the_answer():
        real_commit()
        raise psycopg.OperationalError("connection lost before the COMMIT answer")

    dbapi.commit = commit_then_lose_the_answer


@pytest.mark.parametrize(
    ("lose", "committed"),
    [(_terminate_own_backend, False), (_answer_lost_after_server_commit, True)],
)
@pytest.mark.parametrize("already_frozen", [False, True])
def test_lost_connection_at_commit_is_unknown_and_never_half_stored(
    scenario, lose, committed, already_frozen
):
    if already_frozen:
        run_to_commit(scenario, new_participant(scenario), confirmation(scenario))
    base_ref = stored(scenario)[1]
    base_count = len(stored(scenario)[2])
    participant = new_participant(scenario)

    h = Harness(scenario, participant, confirm=confirmation(scenario))
    outcome = "committed"
    try:
        h.write_assignment()
        lose(h.session)
        try:
            h.session.commit()
        except DBAPIError:
            outcome = "unknown"
    finally:
        h.finish()

    assert outcome == "unknown"
    frozen_at, ref, assignments, _ = stored(scenario)
    mine = [a for a in assignments if a.participant_id == participant]
    # Together or neither, never one of them.
    assert len(mine) == (1 if committed else 0)
    assert len(assignments) == base_count + len(mine)
    if committed:
        assert frozen_at is not None
        assert mine[0].definition_ref == ref
    elif not already_frozen:
        assert (frozen_at, ref) == (None, None)
    else:
        assert ref == base_ref


# 5.4: concurrency


def _wait_until_blocked(s: Scenario, timeout: float = 5.0) -> None:
    """Return once some backend waits on a lock, so the interleaving is forced."""
    deadline = time.monotonic() + timeout
    with s.engine.connect() as conn:
        while time.monotonic() < deadline:
            waiting = conn.execute(
                text("SELECT count(*) FROM pg_stat_activity WHERE wait_event_type = 'Lock'")
            ).scalar_one()
            conn.rollback()
            if waiting:
                return
            time.sleep(0.05)
    raise AssertionError("no session became blocked on the experiment lock")


def _in_thread(fn, results: dict, key: str) -> threading.Thread:
    def run():
        try:
            results[key] = fn()
        except Exception as exc:  # noqa: BLE001 - the outcome is asserted by the test
            results[key] = exc

    thread = threading.Thread(target=run)
    thread.start()
    return thread


def _commit_in_new_session(s: Scenario, confirm: str | None, path: str | None = None):
    with Session(s.engine) as session:
        result = commit_assignment(
            session,
            expected_experiment_id=uuid.UUID(s.experiment),
            path_id=uuid.UUID(path or s.path),
            confirmation=confirm,
            clock=SystemClock(),
        )
        session.commit()
        return result


def _rename_in_new_session(s: Scenario, name: str):
    with Session(s.engine) as session:
        authoring.rename_experiment(session, uuid.UUID(s.experiment), name, SystemClock())
        session.commit()


def test_an_edit_processed_before_the_commit_makes_the_older_confirmation_stale(scenario):
    seen = confirmation(scenario)
    editor = Session(scenario.engine)
    authoring.rename_experiment(editor, uuid.UUID(scenario.experiment), "edited", SystemClock())
    results: dict = {}
    thread = _in_thread(lambda: _commit_in_new_session(scenario, seen), results, "commit")
    _wait_until_blocked(scenario)
    editor.commit()
    editor.close()
    thread.join()

    assert isinstance(results["commit"], ConfirmationStale)
    assert stored(scenario)[:2] == (None, None)


def test_a_commit_processed_first_rejects_the_waiting_edit_as_frozen(scenario):
    holder = Session(scenario.engine)
    result = commit_assignment(
        holder,
        expected_experiment_id=uuid.UUID(scenario.experiment),
        path_id=uuid.UUID(scenario.path),
        confirmation=confirmation(scenario),
        clock=SystemClock(),
    )
    results: dict = {}
    thread = _in_thread(lambda: _rename_in_new_session(scenario, "late"), results, "edit")
    _wait_until_blocked(scenario)
    holder.commit()
    holder.close()
    thread.join()

    assert isinstance(results["edit"], ExperimentFrozen)
    assert stored(scenario)[1] == result.definition_ref


def test_two_concurrent_commits_return_one_reference_and_one_freeze(scenario):
    seen = confirmation(scenario)
    barrier = threading.Barrier(2)
    results: dict = {}

    def commit(path):
        barrier.wait()
        return _commit_in_new_session(scenario, seen, path)

    threads = [
        _in_thread(lambda: commit(scenario.path), results, "a"),
        _in_thread(lambda: commit(scenario.other_path), results, "b"),
    ]
    for t in threads:
        t.join()

    assert not any(isinstance(r, Exception) for r in results.values()), results
    assert results["a"].definition_ref == results["b"].definition_ref == stored(scenario)[1]


def test_edit_racing_a_commit_ends_in_one_consistent_state(scenario):
    seen = confirmation(scenario)
    barrier = threading.Barrier(2)
    results: dict = {}

    def commit():
        barrier.wait()
        return _commit_in_new_session(scenario, seen)

    def edit():
        barrier.wait()
        _rename_in_new_session(scenario, "raced")

    threads = [_in_thread(commit, results, "commit"), _in_thread(edit, results, "edit")]
    for t in threads:
        t.join()

    frozen_at, ref, _, _ = stored(scenario)
    if isinstance(results["commit"], ConfirmationStale):
        # The edit won: the definition changed and nothing is frozen.
        assert results["edit"] is None
        assert (frozen_at, ref) == (None, None)
    else:
        # The commit won: it froze the evaluated content and the edit was refused.
        assert isinstance(results["edit"], ExperimentFrozen)
        assert results["commit"].definition_ref == ref
        with Session(scenario.engine) as session:
            assert read_definition(session, uuid.UUID(scenario.experiment)).name != "raced"


def test_reads_stay_available_and_identical_after_the_freeze_and_failed_writes(scenario):
    _commit_in_new_session(scenario, confirmation(scenario))
    with Session(scenario.engine) as session:
        before = read_definition(session, uuid.UUID(scenario.experiment))
        preview = get_assignment_preview(session, scenario.experiment)

    with pytest.raises(ExperimentFrozen):
        _rename_in_new_session(scenario, "after")
    with pytest.raises(ConfirmationStale):
        _commit_in_new_session(scenario, f"{scenario.experiment}:999")

    with Session(scenario.engine) as session:
        assert read_definition(session, uuid.UUID(scenario.experiment)) == before
        assert get_assignment_preview(session, scenario.experiment) == preview
        assert preview.frozen is True
        assert check_path_assignable(session, scenario.path).assignable is True


def test_another_experiment_stays_editable_while_one_is_frozen(scenario, committed_client_factory):
    _commit_in_new_session(scenario, confirmation(scenario))
    client = committed_client_factory()
    other = client.post("/api/v1/researcher/experiments", json={"name": "other"}).json()["id"]

    response = client.patch(f"/api/v1/researcher/experiments/{other}", json={"name": "renamed"})

    assert response.status_code == 200
