"""Concurrency outcomes of the submission confirmation on real PostgreSQL (Spec 03 task 4.4;
Requirements 6.6, 6.11, 6.12, 8.9). Threads share a barrier and use separate connections on a
scratch database."""

import threading
from datetime import timedelta

import pytest
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.ids import new_id
from app.modules.runtime.idempotency import content_sha256
from app.modules.runtime.models import ActivityProgress, Participation, Submission
from app.modules.runtime.service import (
    AlreadySubmitted,
    RuntimeService,
    SubmissionOutcomeUnknown,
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


def test_a_failing_request_never_undoes_another_confirmation(
    scratch, clock, participants, experiments
):
    flow, _ = _started_flow(scratch, clock, participants, experiments)
    classes = [_FailingService, RuntimeService, _FailingService, RuntimeService]
    jobs = [(cls, flow.participant_id, flow.id(1), new_id(), "answer") for cls in classes]
    outcomes = _run(scratch, clock, participants, experiments, jobs)
    kinds = [kind for kind, _ in outcomes]
    # Technical failures are reported as unknown outcomes, and the healthy request that gets
    # the lock first confirms. The later healthy request is rejected, never confirmed twice.
    assert set(kinds) <= {"ok", SubmissionOutcomeUnknown, AlreadySubmitted}
    assert kinds.count("ok") == 1
    assert _submission_count(scratch) == 1
    with Session(scratch.engine) as db:
        stored = db.scalar(select(Submission))
        confirmed = next(result for kind, result in outcomes if kind == "ok")
        assert stored.submission_id == confirmed.submission_id
    _assert_consistent(scratch)


def test_every_concurrent_request_failing_leaves_zero_confirmations(
    scratch, clock, participants, experiments
):
    flow, _ = _started_flow(scratch, clock, participants, experiments)
    jobs = [(_FailingService, flow.participant_id, flow.id(1), new_id(), "x")] * 4
    outcomes = _run(scratch, clock, participants, experiments, jobs)
    assert [kind for kind, _ in outcomes] == [SubmissionOutcomeUnknown] * 4
    assert _submission_count(scratch) == 0
    with Session(scratch.engine) as db:
        assert db.scalar(select(ActivityProgress.state).order_by(ActivityProgress.position)) == (
            "in_progress"
        )
    _assert_consistent(scratch)


def test_the_database_rejects_a_second_submission_for_one_participant_and_activity(
    scratch, clock, participants, experiments
):
    flow, _ = _started_flow(scratch, clock, participants, experiments)
    key = new_id()
    _run(
        scratch,
        clock,
        participants,
        experiments,
        [(RuntimeService, flow.participant_id, flow.id(1), key, "a")],
    )
    with Session(scratch.engine) as db:
        first = db.scalar(select(Submission))
        db.add(
            Submission(
                activity_progress_id=new_id(),
                participant_id=first.participant_id,
                activity_id=first.activity_id,
                raw_output="b",
                submitted_at=first.submitted_at + timedelta(seconds=1),
                idempotency_key=new_id(),
                content_sha256=content_sha256("b"),
            )
        )
        with pytest.raises(IntegrityError):
            db.flush()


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
