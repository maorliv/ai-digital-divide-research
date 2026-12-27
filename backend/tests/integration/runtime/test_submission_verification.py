"""Verified resolution of a failed or uncertain submission confirmation on real PostgreSQL (Spec
03 task 5.1, design Submit sequence step 7, DA-2, PA-9; Requirements 3.23, 6.7, 7.3, 10.20). A
second connection holding the activity row lock with an uncommitted submission stands for the
unresolved original transaction."""

import threading

import pytest
from sqlalchemy import func, select
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app.core.ids import new_id
from app.modules.runtime.idempotency import content_sha256
from app.modules.runtime.models import (
    ActivityProgress,
    Participation,
    Submission,
    SubmissionInterruption,
)
from app.modules.runtime.schemas import SubmissionConfirmation
from app.modules.runtime.service import (
    AlreadySubmitted,
    IdempotencyKeyReuse,
    RuntimeService,
    SubmissionNotConfirmed,
    SubmissionOutcomeUnknown,
)
from tests.integration.runtime.test_submission_concurrency import (
    _lock_waiters,
    _started_flow,
    _wait_for,
)
from tests.integration.runtime.test_submission_concurrency import scratch as scratch  # noqa: F401

SHORT_MS = 200
LONG_MS = 10_000


def _row(db: Session, participant_id, activity_id, *, lock: bool = False) -> ActivityProgress:
    query = (
        select(ActivityProgress)
        .join(Participation, Participation.id == ActivityProgress.participation_id)
        .where(
            Participation.participant_id == participant_id,
            ActivityProgress.activity_id == activity_id,
        )
    )
    row = db.scalar(query.with_for_update() if lock else query)
    assert row is not None
    return row


def _hold_uncommitted(scratch, flow, clock, key, text):  # noqa: F811
    """The original transaction: row lock, submission insert and state update, not committed."""
    holder = Session(scratch.engine)
    row = _row(holder, flow.participant_id, flow.id(1), lock=True)
    submission = Submission(
        activity_progress_id=row.id,
        participant_id=flow.participant_id,
        activity_id=row.activity_id,
        raw_output=text,
        submitted_at=clock.now(),
        idempotency_key=key,
        content_sha256=content_sha256(text),
    )
    holder.add(submission)
    row.state, row.ended_at, row.duration_ms = "completed", clock.now(), 0
    holder.flush()
    return holder, submission.submission_id, row.id


def _verify(scratch, clock, participants, experiments, flow, row_id, key, text, timeout_ms):  # noqa: F811
    with Session(scratch.engine) as db:
        service = RuntimeService(
            db, clock, participants, experiments, verification_lock_timeout_ms=timeout_ms
        )
        return service._verify_outcome(
            flow.participant_id, row_id, flow.id(1), key, content_sha256(text), clock.now()
        )


def _verify_in_thread(*args):
    outcome: dict[str, object] = {}

    def worker():
        try:
            outcome["result"] = _verify(*args)
        except Exception as exc:  # noqa: BLE001 - classified by the assertions
            outcome["result"] = exc

    thread = threading.Thread(target=worker)
    thread.start()
    return thread, outcome


def _submit(scratch, clock, participants, experiments, flow, key, text, activity=1):  # noqa: F811
    with Session(scratch.engine) as db:
        return RuntimeService(db, clock, participants, experiments).submit(
            flow.participant_id, flow.id(activity), key, text, clock.now()
        )


def _interruptions(scratch) -> list[SubmissionInterruption]:  # noqa: F811
    with Session(scratch.engine) as db:
        return list(db.scalars(select(SubmissionInterruption)))


def _submission_count(scratch) -> int:  # noqa: F811
    with Session(scratch.engine) as db:
        return db.scalar(select(func.count()).select_from(Submission))


def test_a_held_original_times_out_as_unknown_and_a_retry_after_its_commit_returns_it(
    scratch,  # noqa: F811
    clock,
    participants,
    experiments,
):
    flow, _ = _started_flow(scratch, clock, participants, experiments)
    key = new_id()
    holder, held_id, row_id = _hold_uncommitted(scratch, flow, clock, key, "answer")
    try:
        with pytest.raises(SubmissionOutcomeUnknown):
            _verify(
                scratch, clock, participants, experiments, flow, row_id, key, "answer", SHORT_MS
            )
        assert _interruptions(scratch) == []
        holder.commit()
    finally:
        holder.close()
    retry = _submit(scratch, clock, participants, experiments, flow, key, "answer")
    assert retry == SubmissionConfirmation(submission_id=held_id, activity_id=flow.id(1))
    assert _submission_count(scratch) == 1


def test_a_plain_lookup_misses_the_held_original(scratch, clock, participants, experiments):  # noqa: F811
    """Regression check: without the row lock a read reports nothing saved while the original
    transaction can still commit, so the verification must not omit the lock."""
    flow, _ = _started_flow(scratch, clock, participants, experiments)
    key = new_id()
    holder, _, _ = _hold_uncommitted(scratch, flow, clock, key, "answer")
    try:
        with Session(scratch.engine) as db:
            assert db.scalar(select(Submission)) is None
            assert _row(db, flow.participant_id, flow.id(1)).state == "in_progress"
        holder.commit()
    finally:
        holder.close()
    assert _submission_count(scratch) == 1


def test_a_commit_during_the_wait_returns_the_original_confirmation(
    scratch,  # noqa: F811
    clock,
    participants,
    experiments,
):
    flow, _ = _started_flow(scratch, clock, participants, experiments)
    key = new_id()
    holder, held_id, row_id = _hold_uncommitted(scratch, flow, clock, key, "answer")
    try:
        thread, outcome = _verify_in_thread(
            scratch, clock, participants, experiments, flow, row_id, key, "answer", LONG_MS
        )
        _wait_for(lambda: _lock_waiters(scratch) == 1)
        holder.commit()
        thread.join(30)
        assert not thread.is_alive()
    finally:
        holder.close()
    assert outcome["result"] == SubmissionConfirmation(
        submission_id=held_id, activity_id=flow.id(1)
    )
    assert _interruptions(scratch) == []


def test_a_rollback_during_the_wait_returns_not_confirmed_with_one_record(
    scratch,  # noqa: F811
    clock,
    participants,
    experiments,
):
    flow, _ = _started_flow(scratch, clock, participants, experiments)
    key = new_id()
    holder, _, row_id = _hold_uncommitted(scratch, flow, clock, key, "answer")
    try:
        thread, outcome = _verify_in_thread(
            scratch, clock, participants, experiments, flow, row_id, key, "answer", LONG_MS
        )
        _wait_for(lambda: _lock_waiters(scratch) == 1)
        holder.rollback()
        thread.join(30)
        assert not thread.is_alive()
    finally:
        holder.close()
    assert isinstance(outcome["result"], SubmissionNotConfirmed)
    records = _interruptions(scratch)
    assert [(r.activity_progress_id, r.attempt_received_at) for r in records] == [
        (row_id, clock.now())
    ]
    assert _submission_count(scratch) == 0
    # The non-confirmation is definitive, so a retry confirms.
    _submit(scratch, clock, participants, experiments, flow, key, "answer")
    assert _submission_count(scratch) == 1


def test_a_dropped_client_connection_with_an_open_transaction_ends_in_unknown(
    scratch,  # noqa: F811
    clock,
    participants,
    experiments,
    monkeypatch,
):
    flow, _ = _started_flow(scratch, clock, participants, experiments)
    key = new_id()
    lost = OperationalError("COMMIT", {}, Exception("connection lost"), connection_invalidated=True)

    def raise_lost():
        raise lost

    with Session(scratch.engine) as db:
        service = RuntimeService(
            db, clock, participants, experiments, verification_lock_timeout_ms=SHORT_MS
        )
        real_commit = db.commit
        calls = 0

        def commit():
            # The first commit ends the read snapshot before the row lock.
            nonlocal calls
            calls += 1
            if calls < 2:
                return real_commit()
            raise lost

        # Neither the commit nor the rollback reaches the server, so the server-side
        # transaction keeps the row lock with its uncommitted writes.
        monkeypatch.setattr(db, "commit", commit)
        monkeypatch.setattr(db, "rollback", raise_lost)
        with pytest.raises(SubmissionOutcomeUnknown):
            service.submit(flow.participant_id, flow.id(1), key, "answer", clock.now())
        assert _interruptions(scratch) == []
        monkeypatch.undo()
        db.rollback()
    assert _submission_count(scratch) == 0
    _submit(scratch, clock, participants, experiments, flow, key, "answer")
    assert _submission_count(scratch) == 1


def test_a_failure_after_a_successful_commit_returns_the_original_with_no_record(
    scratch,  # noqa: F811
    clock,
    participants,
    experiments,
    monkeypatch,
):
    flow, _ = _started_flow(scratch, clock, participants, experiments)
    with Session(scratch.engine) as db:
        service = RuntimeService(db, clock, participants, experiments)
        real_commit = db.commit
        calls = 0

        def commit():
            nonlocal calls
            calls += 1
            real_commit()
            if calls == 2:
                raise OperationalError("COMMIT", {}, Exception("acknowledgement lost"))

        monkeypatch.setattr(db, "commit", commit)
        result = service.submit(flow.participant_id, flow.id(1), new_id(), "answer", clock.now())
    with Session(scratch.engine) as db:
        stored = db.scalar(select(Submission))
        assert stored is not None
        assert result == SubmissionConfirmation(
            submission_id=stored.submission_id, activity_id=flow.id(1)
        )
    assert _interruptions(scratch) == []


def _store(scratch, flow, clock, activity, key, text, participant_id=None):  # noqa: F811
    """A confirmed submission written directly, without the activity's state change."""
    with Session(scratch.engine) as db:
        row = _row(db, participant_id or flow.participant_id, flow.id(activity))
        db.add(
            Submission(
                activity_progress_id=row.id,
                participant_id=participant_id or flow.participant_id,
                activity_id=row.activity_id,
                raw_output=text,
                submitted_at=clock.now(),
                idempotency_key=key,
                content_sha256=content_sha256(text),
            )
        )
        db.commit()


def _first_row_id(scratch, participant_id, flow) -> object:  # noqa: F811
    with Session(scratch.engine) as db:
        return _row(db, participant_id, flow.id(1)).id


def test_a_key_match_with_a_different_hash_is_key_reuse(scratch, clock, participants, experiments):  # noqa: F811
    flow, _ = _started_flow(scratch, clock, participants, experiments)
    key = new_id()
    _submit(scratch, clock, participants, experiments, flow, key, "original")
    row_id = _first_row_id(scratch, flow.participant_id, flow)
    with pytest.raises(IdempotencyKeyReuse):
        _verify(scratch, clock, participants, experiments, flow, row_id, key, "other", SHORT_MS)
    assert _interruptions(scratch) == []


def test_a_participant_and_activity_match_under_another_key_is_already_submitted(
    scratch,  # noqa: F811
    clock,
    participants,
    experiments,
):
    flow, _ = _started_flow(scratch, clock, participants, experiments)
    _submit(scratch, clock, participants, experiments, flow, new_id(), "answer")
    row_id = _first_row_id(scratch, flow.participant_id, flow)
    with pytest.raises(AlreadySubmitted):
        _verify(
            scratch, clock, participants, experiments, flow, row_id, new_id(), "answer", SHORT_MS
        )
    assert _interruptions(scratch) == []


def test_key_and_hash_on_another_activity_or_participant_are_no_confirmation(
    scratch,  # noqa: F811
    clock,
    participants,
    experiments,
):
    flow, (_, other) = _started_flow(scratch, clock, participants, experiments, 2)
    key = new_id()
    # The same key and text on the participant's other activity and on another participant's
    # same activity; the verified activity itself is still in progress with no submission.
    _store(scratch, flow, clock, 2, key, "answer")
    _store(scratch, flow, clock, 1, key, "answer", participant_id=other)
    row_id = _first_row_id(scratch, flow.participant_id, flow)
    with pytest.raises(SubmissionNotConfirmed):
        _verify(scratch, clock, participants, experiments, flow, row_id, key, "answer", SHORT_MS)
    assert [r.activity_progress_id for r in _interruptions(scratch)] == [row_id]
