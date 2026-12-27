"""All-or-nothing submission confirmation, timing, attribution, finish and retry handling (Spec 03
tasks 4.2 and 4.3; Requirements 2.5, 2.6, 2.12, 3.2, 3.3, 3.10 to 3.12, 3.15, 3.22, 3.24, 6.2 to
6.4, 6.8, 6.10, 7.11, 11.3, 11.4, 11.6). Faults are injected between the statements of the
confirmation transaction."""

from datetime import timedelta

import pytest
from sqlalchemy import func, select
from sqlalchemy.exc import OperationalError

from app.core.ids import new_id
from app.modules.runtime.idempotency import content_sha256
from app.modules.runtime.models import (
    ActivityProgress,
    Participation,
    Submission,
    SubmissionInterruption,
)
from app.modules.runtime.service import RuntimeService
from tests.integration.runtime.test_start_activity import (
    ENTRY,
    START,
    Flow,
    _rows,
    _start,
)
from tests.integration.runtime.test_start_activity import flow as flow  # noqa: F401
from tests.integration.runtime.test_submission_classification import KEY, _submit

CODE_2 = "SYN-002"


def _submissions(db) -> list[Submission]:
    db.expire_all()
    return list(db.scalars(select(Submission)))


def _finished_at(db):
    db.expire_all()
    return db.scalar(select(Participation.session_finished_at))


def _interruptions(db) -> int:
    return db.scalar(select(func.count()).select_from(SubmissionInterruption))


def _mismatched_submissions(db) -> int:
    """Submissions whose participant or activity differs from the rows they reference."""
    return db.scalar(
        select(func.count())
        .select_from(Submission)
        .join(ActivityProgress, ActivityProgress.id == Submission.activity_progress_id)
        .join(Participation, Participation.id == ActivityProgress.participation_id)
        .where(
            (Submission.participant_id != Participation.participant_id)
            | (Submission.activity_id != ActivityProgress.activity_id)
        )
    )


def test_confirmation_stores_text_timing_and_experienced_configuration(
    client,
    session,
    flow,
    clock,  # noqa: F811
):
    _start(client, flow)
    clock.set(clock.now() + timedelta(seconds=2, microseconds=500_900))
    response = _submit(client, flow, flow.id(1), text="  my answer\n")
    assert response.status_code == 200
    stored = _submissions(session)[0]
    assert response.json() == {
        "submission_id": str(stored.submission_id),
        "activity_id": str(flow.id(1)),
    }
    assert stored.raw_output == "  my answer\n"
    assert stored.content_sha256 == content_sha256("  my answer\n")
    assert stored.idempotency_key == KEY
    assert stored.submitted_at == clock.now()
    first, second, _ = _rows(session)
    assert (first.state, first.ended_at, first.duration_ms) == ("completed", clock.now(), 2500)
    expected = flow.activities[0]
    assert (first.task_id, first.task_variant_id, first.condition_id, first.position) == (
        expected.task_id,
        expected.task_variant_id,
        expected.condition_id,
        1,
    )
    # The record links to the experienced configuration stored at the lock and at the start.
    assert (stored.activity_progress_id, stored.participant_id, stored.activity_id) == (
        first.id,
        flow.participant_id,
        flow.id(1),
    )
    participation = session.get_one(Participation, first.participation_id)
    assert (
        participation.experiment_id,
        participation.path_id,
        participation.definition_ref,
    ) == (flow.experiment_id, flow.path_id, flow.ref)
    # The next activity is not started automatically.
    assert (second.state, second.started_at) == ("not_started", None)
    assert _finished_at(session) is None


def test_receipt_time_is_captured_before_identification(
    client,
    session,
    flow,
    clock,
    participants,
    monkeypatch,  # noqa: F811
):
    _start(client, flow)
    clock.set(clock.now() + timedelta(seconds=3))
    received_at = clock.now()
    identify = participants.identify_participant

    def slow_identify(credential):
        # Time spent identifying must not move the end boundary (PA-8).
        clock.set(clock.now() + timedelta(seconds=7))
        return identify(credential)

    monkeypatch.setattr(participants, "identify_participant", slow_identify)
    assert _submit(client, flow, flow.id(1)).status_code == 200
    row = _rows(session)[0]
    assert _submissions(session)[0].submitted_at == row.ended_at == received_at
    assert row.duration_ms == 3000


def test_duration_includes_an_earlier_failed_attempt_interval(client, session, flow, clock):  # noqa: F811
    _start(client, flow)
    started_at = _rows(session)[0].started_at
    clock.set(clock.now() + timedelta(seconds=30))
    session.add(
        SubmissionInterruption(
            activity_progress_id=_rows(session)[0].id,
            attempt_received_at=clock.now(),
            created_at=clock.now(),
        )
    )
    session.commit()
    clock.set(clock.now() + timedelta(seconds=45))
    assert _submit(client, flow, flow.id(1)).status_code == 200
    assert _rows(session)[0].duration_ms == int((clock.now() - started_at).total_seconds() * 1000)
    assert _rows(session)[0].duration_ms == 75_000


def _complete_all(client, flow, clock, upto):  # noqa: F811
    for position in range(1, upto + 1):
        assert _start(client, flow, flow.id(position) if position > 1 else None).status_code == 200
        clock.set(clock.now() + timedelta(seconds=10))
        assert _submit(client, flow, flow.id(position), key=new_id()).status_code == 200


def test_only_the_last_confirmation_finishes_the_session_and_replay_keeps_it(
    client,
    session,
    flow,
    clock,  # noqa: F811
):
    _complete_all(client, flow, clock, 2)
    assert _finished_at(session) is None
    # A started last activity without its confirmation does not finish the session either.
    _start(client, flow, flow.id(3))
    assert _finished_at(session) is None
    clock.set(clock.now() + timedelta(seconds=10))
    last_key = new_id()
    assert _submit(client, flow, flow.id(3), key=last_key).status_code == 200
    finished = _finished_at(session)
    assert finished == clock.now()
    clock.set(clock.now() + timedelta(hours=1))
    assert _submit(client, flow, flow.id(3), key=last_key).status_code == 200
    assert _finished_at(session) == finished
    assert len(_submissions(session)) == 3


def _fail(*_args, **_kwargs):
    raise RuntimeError("injected failure")


@pytest.mark.parametrize("step", ["_insert_submission", "_complete_activity"])
def test_failure_between_statements_is_not_confirmed_records_once_and_a_retry_confirms(
    client,
    session,
    flow,
    clock,
    monkeypatch,
    step,  # noqa: F811
):
    _start(client, flow)
    received_at = clock.now()
    with monkeypatch.context() as patch:
        patch.setattr(RuntimeService, step, _fail)
        # A failure before the commit with a successful rollback needs no verification.
        patch.setattr(RuntimeService, "_verify_outcome", _fail)
        response = _submit(client, flow, flow.id(1), text="secret answer")
    assert response.status_code == 503
    assert response.json()["detail"] == {"code": "submission_not_confirmed"}
    assert _submissions(session) == []
    row = _rows(session)[0]
    assert (row.state, row.ended_at, row.duration_ms) == ("in_progress", None, None)
    records = list(session.scalars(select(SubmissionInterruption)))
    assert [(r.activity_progress_id, r.attempt_received_at) for r in records] == [
        (row.id, received_at)
    ]
    assert _submit(client, flow, flow.id(1)).status_code == 200
    assert len(_submissions(session)) == 1
    assert _interruptions(session) == 1


def test_failure_between_the_last_confirmation_and_the_finish_value_persists_neither(
    client,
    session,
    flow,
    clock,
    monkeypatch,  # noqa: F811
):
    _complete_all(client, flow, clock, 2)
    _start(client, flow, flow.id(3))
    with monkeypatch.context() as patch:
        patch.setattr(RuntimeService, "_finish_session_if_last", _fail)
        response = _submit(client, flow, flow.id(3))
    assert response.status_code == 503
    assert len(_submissions(session)) == 2
    assert _rows(session)[2].state == "in_progress"
    assert _finished_at(session) is None


def _patch_commit(monkeypatch, session, *, persist_first: bool):
    """Fails the confirmation commit, which is the second commit of a submit call (the first
    ends the read snapshot before the row lock). `persist_first` makes the commit take effect
    before it raises, which stands for a lost acknowledgement."""
    real_commit = session.commit
    calls = 0

    def commit():
        nonlocal calls
        calls += 1
        if calls < 2:
            return real_commit()
        monkeypatch.setattr(session, "commit", real_commit)
        if persist_first:
            real_commit()
        raise OperationalError("COMMIT", {}, Exception("connection lost"))

    monkeypatch.setattr(session, "commit", commit)


def test_commit_failure_is_unknown_never_not_confirmed_and_a_retry_confirms_once(
    client,
    session,
    flow,
    monkeypatch,  # noqa: F811
):
    _start(client, flow)
    _patch_commit(monkeypatch, session, persist_first=False)
    response = _submit(client, flow, flow.id(1))
    assert response.status_code == 503
    assert response.json()["detail"] == {"code": "submission_outcome_unknown"}
    assert "not_confirmed" not in response.text
    assert _rows(session)[0].state == "in_progress"
    # An unknown outcome is not an observed interruption, so nothing records one (4.3).
    assert _interruptions(session) == 0
    retry = _submit(client, flow, flow.id(1))
    assert retry.status_code == 200
    assert len(_submissions(session)) == 1


def test_lost_acknowledgement_retry_returns_the_original_and_writes_nothing(
    client,
    session,
    flow,
    clock,
    monkeypatch,  # noqa: F811
):
    _start(client, flow)
    clock.set(clock.now() + timedelta(seconds=5))
    _patch_commit(monkeypatch, session, persist_first=True)
    lost = _submit(client, flow, flow.id(1))
    assert lost.status_code == 503
    assert lost.json()["detail"] == {"code": "submission_outcome_unknown"}
    assert _interruptions(session) == 0
    original = _submissions(session)[0]
    before = (_rows(session)[0].ended_at, _rows(session)[0].duration_ms, original.submitted_at)
    clock.set(clock.now() + timedelta(minutes=10))
    retry = _submit(client, flow, flow.id(1))
    assert retry.status_code == 200
    assert retry.json() == {
        "submission_id": str(original.submission_id),
        "activity_id": str(flow.id(1)),
    }
    assert len(_submissions(session)) == 1
    assert (_rows(session)[0].ended_at, _rows(session)[0].duration_ms) == before[:2]
    assert _submissions(session)[0].submitted_at == before[2]
    assert _rows(session)[0].state == "completed"


def test_two_participants_on_one_path_keep_their_own_attribution(
    client,
    session,
    participants,
    flow,  # noqa: F811
):
    _start(client, flow)
    second_id = participants.add_participant(CODE_2)
    participants.assign(second_id, flow.experiment_id, flow.path_id, flow.ref)
    second = Flow.__new__(Flow)
    second.__dict__.update(flow.__dict__, participant_id=second_id)
    second.credential = client.post(ENTRY, json={"participant_code": CODE_2}).json()["credential"]
    assert (
        client.post(
            START, json={}, headers={"Authorization": f"Bearer {second.credential}"}
        ).status_code
        == 200
    )
    assert _submit(client, flow, flow.id(1), text="first", key=new_id()).status_code == 200
    # The other participant's activity, which has the same activity id, stays untouched.
    states = {
        p.participant_id: [
            a.state
            for a in session.scalars(
                select(ActivityProgress)
                .where(ActivityProgress.participation_id == p.id)
                .order_by(ActivityProgress.position)
            )
        ]
        for p in session.scalars(select(Participation))
    }
    assert states[second_id][0] == "in_progress"
    assert len(_submissions(session)) == 1
    assert _submit(client, second, flow.id(1), text="second", key=new_id()).status_code == 200
    stored = {s.participant_id: s for s in _submissions(session)}
    assert set(stored) == {flow.participant_id, second_id}
    assert stored[flow.participant_id].raw_output == "first"
    assert stored[second_id].raw_output == "second"
    assert {s.activity_id for s in stored.values()} == {flow.id(1)}
    assert _mismatched_submissions(session) == 0
