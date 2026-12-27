"""Concurrency outcomes of the submission confirmation on real PostgreSQL (Spec 03 task 4.4;
Requirements 6.6, 6.11, 6.12, 8.9). Threads share a barrier, or events where the ordering must
be forced, and use separate connections on a scratch database."""

import threading
import time
from datetime import timedelta

import psycopg
import pytest
from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.ids import new_id
from app.modules.runtime.idempotency import content_sha256
from app.modules.runtime.models import ActivityProgress, Participation, Submission
from app.modules.runtime.service import (
    AlreadySubmitted,
    RuntimeService,
    SubmissionNotConfirmed,
)
from tests.integration.runtime.test_start_activity import Flow, _ScratchDb
from tests.integration.runtime.test_submission_confirmation import _mismatched_submissions


class _FailingService(RuntimeService):
    def _complete_activity(self, *args, **kwargs):
        raise RuntimeError("injected technical failure")


@pytest.fixture
def scratch(test_database_url):
    db = _ScratchDb(test_database_url)
    yield db
    db.close()


def _started_flow(scratch, clock, participants, experiments, participant_count=1):
    flow = Flow(participants, experiments, (False, True))
    ids = [flow.participant_id]
    for n in range(2, participant_count + 1):
        pid = participants.add_participant(f"SYN-{n:03d}")
        participants.assign(pid, flow.experiment_id, flow.path_id, flow.ref)
        ids.append(pid)
    with Session(scratch.engine) as db:
        for pid in ids:
            RuntimeService(db, clock, participants, experiments).start_current(pid, None)
    return flow, ids


def _run(scratch, clock, participants, experiments, jobs):
    """Each job is (service class, participant id, activity id, key, text)."""
    barrier = threading.Barrier(len(jobs))
    outcomes: list = [None] * len(jobs)

    def worker(index, cls, participant_id, activity_id, key, text):
        with Session(scratch.engine) as db:
            service = cls(db, clock, participants, experiments)
            barrier.wait()
            try:
                result = service.submit(participant_id, activity_id, key, text, clock.now())
                outcomes[index] = ("ok", result)
            except Exception as exc:  # noqa: BLE001 - classified by the assertions
                outcomes[index] = (type(exc), exc)

    threads = [threading.Thread(target=worker, args=(i, *job)) for i, job in enumerate(jobs)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    return outcomes


def _assert_consistent(scratch):
    """A scan at a consistent point: completed if and only if exactly one confirmed submission."""
    with Session(scratch.engine) as db:
        db.connection(execution_options={"isolation_level": "REPEATABLE READ"})
        for row in db.scalars(select(ActivityProgress)):
            count = db.scalar(
                select(func.count())
                .select_from(Submission)
                .where(Submission.activity_progress_id == row.id)
            )
            assert count in (0, 1)
            assert (row.state == "completed") == (count == 1)
        assert _mismatched_submissions(db) == 0


def _submission_count(scratch) -> int:
    with Session(scratch.engine) as db:
        return db.scalar(select(func.count()).select_from(Submission))


def test_same_key_and_text_in_parallel_give_one_confirmation_and_replays(
    scratch, clock, participants, experiments
):
    flow, _ = _started_flow(scratch, clock, participants, experiments)
    key = new_id()
    jobs = [(RuntimeService, flow.participant_id, flow.id(1), key, "same")] * 6
    outcomes = _run(scratch, clock, participants, experiments, jobs)
    assert [kind for kind, _ in outcomes] == ["ok"] * 6
    assert len({result.submission_id for _, result in outcomes}) == 1
    assert _submission_count(scratch) == 1
    _assert_consistent(scratch)


def test_different_keys_in_parallel_give_one_confirmation_and_rejections(
    scratch, clock, participants, experiments
):
    flow, _ = _started_flow(scratch, clock, participants, experiments)
    jobs = [
        (RuntimeService, flow.participant_id, flow.id(1), new_id(), f"text {n}") for n in range(6)
    ]
    outcomes = _run(scratch, clock, participants, experiments, jobs)
    kinds = [kind for kind, _ in outcomes]
    assert kinds.count("ok") == 1
    assert kinds.count(AlreadySubmitted) == 5
    assert _submission_count(scratch) == 1
    _assert_consistent(scratch)


def _lock_waiters(scratch) -> int:
    with scratch.engine.connect() as conn:
        return conn.scalar(
            text(
                "SELECT count(*) FROM pg_stat_activity"
                " WHERE datname = current_database() AND wait_event_type = 'Lock'"
            )
        )


def _wait_for(predicate, timeout_s: float = 10.0) -> None:
    deadline = time.monotonic() + timeout_s
    while not predicate():
        assert time.monotonic() < deadline, "condition not reached in time"
        time.sleep(0.02)


def test_a_failing_request_never_undoes_another_confirmation(
    scratch, clock, participants, experiments
):
    """The ordering is forced, so the injected failure always runs: the failing request holds
    the row lock with its insert and state update flushed, and fails only once both healthy
    requests are verified to be waiting on that lock."""
    flow, _ = _started_flow(scratch, clock, participants, experiments)
    holding, release = threading.Event(), threading.Event()
    injected: list[str] = []

    class HoldThenFail(RuntimeService):
        def _complete_activity(self, row, received_at):
            super()._complete_activity(row, received_at)
            holding.set()
            assert release.wait(10)
            injected.append("failed")
            raise RuntimeError("injected technical failure")

    outcomes: dict[str, tuple] = {}

    def worker(name, cls):
        with Session(scratch.engine) as db:
            service = cls(db, clock, participants, experiments)
            try:
                result = service.submit(
                    flow.participant_id, flow.id(1), new_id(), name, clock.now()
                )
                outcomes[name] = ("ok", result)
            except Exception as exc:  # noqa: BLE001 - classified by the assertions
                outcomes[name] = (type(exc), exc)

    failing = threading.Thread(target=worker, args=("failing", HoldThenFail))
    failing.start()
    assert holding.wait(10)
    # The held insert is not visible to anyone else.
    assert _submission_count(scratch) == 0
    healthy = [threading.Thread(target=worker, args=(n, RuntimeService)) for n in ("h1", "h2")]
    for t in healthy:
        t.start()
    _wait_for(lambda: _lock_waiters(scratch) == 2)
    release.set()
    for t in (failing, *healthy):
        t.join(30)
        assert not t.is_alive()

    assert injected == ["failed"]
    # The failure came before the commit and its rollback succeeded.
    assert outcomes["failing"][0] is SubmissionNotConfirmed
    assert {outcomes["h1"][0], outcomes["h2"][0]} == {"ok", AlreadySubmitted}
    winner = next(n for n in ("h1", "h2") if outcomes[n][0] == "ok")
    with Session(scratch.engine) as db:
        stored = db.scalars(select(Submission)).all()
        assert [(s.submission_id, s.raw_output) for s in stored] == [
            (outcomes[winner][1].submission_id, winner)
        ]
    _assert_consistent(scratch)


def test_every_concurrent_request_failing_leaves_zero_confirmations(
    scratch, clock, participants, experiments
):
    flow, _ = _started_flow(scratch, clock, participants, experiments)
    jobs = [(_FailingService, flow.participant_id, flow.id(1), new_id(), "x")] * 4
    outcomes = _run(scratch, clock, participants, experiments, jobs)
    assert [kind for kind, _ in outcomes] == [SubmissionNotConfirmed] * 4
    assert _submission_count(scratch) == 0
    with Session(scratch.engine) as db:
        assert db.scalar(select(ActivityProgress.state).order_by(ActivityProgress.position)) == (
            "in_progress"
        )
    _assert_consistent(scratch)


@pytest.mark.parametrize(
    ("duplicate", "constraint"),
    [
        ("participant_and_activity", "uq_submission_participant_activity"),
        ("activity_row", "uq_submission_activity_progress_id"),
    ],
)
def test_the_database_rejects_a_second_submission_by_its_unique_constraint(
    scratch, clock, participants, experiments, duplicate, constraint
):
    """The second insert references an existing activity row, so no foreign key can fail and
    only the named unique constraint can reject it."""
    flow, _ = _started_flow(scratch, clock, participants, experiments)
    _run(
        scratch,
        clock,
        participants,
        experiments,
        [(RuntimeService, flow.participant_id, flow.id(1), new_id(), "a")],
    )
    with Session(scratch.engine) as db:
        first = db.scalar(select(Submission))
        rows = db.scalars(select(ActivityProgress).order_by(ActivityProgress.position)).all()
        second_row = rows[1]
        if duplicate == "participant_and_activity":
            progress_id, activity_id = second_row.id, first.activity_id
        else:
            progress_id, activity_id = first.activity_progress_id, second_row.activity_id
        db.add(
            Submission(
                activity_progress_id=progress_id,
                participant_id=first.participant_id,
                activity_id=activity_id,
                raw_output="b",
                submitted_at=first.submitted_at + timedelta(seconds=1),
                idempotency_key=new_id(),
                content_sha256=content_sha256("b"),
            )
        )
        with pytest.raises(IntegrityError) as caught:
            db.flush()
    assert isinstance(caught.value.orig, psycopg.errors.UniqueViolation)
    assert caught.value.orig.diag.constraint_name == constraint
    assert _submission_count(scratch) == 1


def test_two_participants_submitting_concurrently_are_attributed_to_their_own_rows(
    scratch, clock, participants, experiments
):
    flow, (first_id, second_id) = _started_flow(
        scratch, clock, participants, experiments, participant_count=2
    )
    jobs = [
        (RuntimeService, first_id, flow.id(1), new_id(), "first participant"),
        (RuntimeService, second_id, flow.id(1), new_id(), "second participant"),
    ]
    outcomes = _run(scratch, clock, participants, experiments, jobs)
    assert [kind for kind, _ in outcomes] == ["ok", "ok"]
    with Session(scratch.engine) as db:
        stored = {s.participant_id: s for s in db.scalars(select(Submission))}
        assert set(stored) == {first_id, second_id}
        assert stored[first_id].raw_output == "first participant"
        assert stored[second_id].raw_output == "second participant"
        for participant_id, submission in stored.items():
            row = db.scalar(
                select(ActivityProgress)
                .join(Participation, Participation.id == ActivityProgress.participation_id)
                .where(
                    Participation.participant_id == participant_id,
                    ActivityProgress.activity_id == flow.id(1),
                )
            )
            assert submission.activity_progress_id == row.id
            assert row.state == "completed"
        assert _mismatched_submissions(db) == 0
    _assert_consistent(scratch)
