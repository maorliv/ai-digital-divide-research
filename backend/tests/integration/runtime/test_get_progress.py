"""`get_progress` for `monitoring`: rows, measurement indicator, finish value, partial output and
results consistency (Spec 03 task 6.2; Requirements 8.4, 8.7, 8.10, 8.11, 8.12, 11.5; contract
`runtime-results-access.md`). The known-participant check and the omission of unstarted rows
follow provisional decisions and are in `test_get_progress_known_participant.py`."""

from datetime import timedelta

import pytest

from app.core.database import Base
from app.core.ids import new_id
from app.modules.runtime.models import SubmissionInterruption
from app.modules.runtime.schemas import Measurement, Progress, ProgressActivity
from app.modules.runtime.service import get_progress, list_submissions
from tests.integration.runtime.test_list_submissions import _snapshot
from tests.integration.runtime.test_start_activity import _rows, _start
from tests.integration.runtime.test_start_activity import flow as flow  # noqa: F401
from tests.integration.runtime.test_submission_classification import _submit


def _progress(session, flow, participants) -> Progress:  # noqa: F811
    return get_progress(session, flow.participant_id, participants)


def _confirm(client, flow, position: int) -> None:  # noqa: F811
    assert _submit(client, flow, flow.id(position), key=new_id()).status_code == 200


def test_rows_carry_the_contract_fields_and_the_three_indicator_values(
    client,
    session,
    participants,
    flow,
    clock,  # noqa: F811
):
    t0 = clock.now()
    _start(client, flow)
    clock.set(t0 + timedelta(seconds=2, milliseconds=500))
    _confirm(client, flow, 1)
    _start(client, flow, flow.id(2))
    # A terminal non-completed row without a reliable end, set directly because no V1 path
    # reaches such a state (PA-11).
    rows = _rows(session)
    rows[2].state, rows[2].started_at = "timed_out", t0
    session.flush()

    def row(position, state, started_at, measurement, ended_at=None, duration_ms=None):
        activity = flow.activities[position - 1]
        return ProgressActivity(
            activity_id=activity.activity_id,
            position=position,
            experiment_id=flow.experiment_id,
            path_id=flow.path_id,
            definition_ref=flow.ref,
            task_variant_id=activity.task_variant_id,
            condition_id=activity.condition_id,
            state=state,
            started_at=started_at,
            ended_at=ended_at,
            duration_ms=duration_ms,
            measurement=Measurement(status=measurement),
        )

    end = clock.now()
    assert _progress(session, flow, participants) == Progress(
        participant_id=flow.participant_id,
        activities=(
            row(1, "completed", t0, "measured", ended_at=end, duration_ms=2500),
            row(2, "in_progress", end, "in_progress"),
            row(3, "timed_out", t0, "unavailable"),
        ),
    )


def test_a_stored_zero_duration_is_returned_as_a_value(
    client,
    session,
    participants,
    flow,  # noqa: F811
):
    _start(client, flow)
    _confirm(client, flow, 1)

    (first,) = _progress(session, flow, participants).activities
    assert first.duration_ms == 0
    assert first.measurement == Measurement(status="measured")


def test_a_stored_duration_is_returned_and_never_recomputed(
    client,
    session,
    participants,
    flow,
    clock,  # noqa: F811
):
    _start(client, flow)
    clock.set(clock.now() + timedelta(seconds=3))
    _confirm(client, flow, 1)
    row = _rows(session)[0]
    row.duration_ms = 7
    session.flush()

    assert _progress(session, flow, participants).activities[0].duration_ms == 7


def test_an_unreliable_end_reports_no_end_values(
    client,
    session,
    participants,
    flow,
    clock,  # noqa: F811
):
    _start(client, flow)
    rows = _rows(session)
    # One row has an end without a duration and the other has neither; both are unreliable.
    rows[0].state, rows[0].ended_at = "failed", clock.now() + timedelta(seconds=1)
    rows[1].state, rows[1].started_at = "incomplete", clock.now()
    session.flush()

    activities = _progress(session, flow, participants).activities
    assert [(a.state, a.ended_at, a.duration_ms) for a in activities] == [
        ("failed", None, None),
        ("incomplete", None, None),
    ]
    assert {a.measurement for a in activities} == {Measurement(status="unavailable")}


def test_session_finished_at_only_after_the_last_confirmation(
    client,
    session,
    participants,
    flow,
    clock,  # noqa: F811
):
    for position in (1, 2):
        _start(client, flow, flow.id(position) if position > 1 else None)
        _confirm(client, flow, position)
        assert _progress(session, flow, participants).session_finished_at is None
    _start(client, flow, flow.id(3))
    assert _progress(session, flow, participants).session_finished_at is None
    clock.set(clock.now() + timedelta(seconds=1))
    _confirm(client, flow, 3)

    progress = _progress(session, flow, participants)
    assert progress.session_finished_at == clock.now()
    assert {a.state for a in progress.activities} == {"completed"}


def test_partial_output_is_returned_separately_and_never_counted(
    client,
    session,
    participants,
    flow,  # noqa: F811
):
    _start(client, flow)
    _confirm(client, flow, 1)
    _start(client, flow, flow.id(2))
    rows = _rows(session)
    rows[1].state, rows[1].partial_output = "incomplete", "draft two"
    session.flush()

    activities = _progress(session, flow, participants).activities
    assert [(a.state, a.partial_output) for a in activities] == [
        ("completed", None),
        ("incomplete", "draft two"),
    ]
    assert [r.activity_id for r in list_submissions(session)] == [flow.id(1)]


def test_no_interruption_record_appears_in_any_result(
    client,
    session,
    participants,
    flow,
    clock,  # noqa: F811
):
    _start(client, flow)
    _confirm(client, flow, 1)
    _start(client, flow, flow.id(2))
    before = (_progress(session, flow, participants), list_submissions(session))
    for row in _rows(session)[:2]:
        session.add(
            SubmissionInterruption(
                activity_progress_id=row.id,
                attempt_received_at=clock.now(),
                created_at=clock.now(),
            )
        )
    session.flush()

    after = (_progress(session, flow, participants), list_submissions(session))
    assert after == before
    assert "interruption" not in repr(after)


def test_reads_without_modifying_data_and_returns_dtos_only(
    client,
    session,
    participants,
    flow,
    monkeypatch,  # noqa: F811
):
    _start(client, flow)
    _confirm(client, flow, 1)
    _start(client, flow, flow.id(2))
    before = _snapshot(session)
    for method in ("commit", "rollback", "close"):
        monkeypatch.setattr(session, method, pytest.fail)

    progress = _progress(session, flow, participants)

    assert not session.new and not session.dirty and not session.deleted
    monkeypatch.undo()
    assert _snapshot(session) == before
    assert type(progress) is Progress and type(progress.activities) is tuple
    for activity in progress.activities:
        assert type(activity) is ProgressActivity
        assert not any(isinstance(value, Base) for value in vars(activity).values())
    assert not any(isinstance(value, Base) for value in vars(progress).values())


# Results consistency (8.9, 8.10): at a consistent point an activity is `completed` if and only
# if exactly one confirmed submission for it is listed.


def _contradictions(session, flow, participants, between=None) -> set:  # noqa: F811
    progress = _progress(session, flow, participants)
    if between is not None:
        between()
    submitted = [
        r.activity_id for r in list_submissions(session, participant_id=flow.participant_id)
    ]
    completed = {a.activity_id for a in progress.activities if a.state == "completed"}
    duplicated = {a for a in submitted if submitted.count(a) > 1}
    return (completed ^ set(submitted)) | duplicated


def _assert_consistent(session, flow, participants, between=None) -> None:  # noqa: F811
    """A difference that a repeated read removes is read skew. One that persists is a defect."""
    if _contradictions(session, flow, participants, between):
        assert not _contradictions(session, flow, participants), "persistent contradiction"


def test_a_confirmation_between_reads_is_read_skew(
    client,
    session,
    participants,
    flow,  # noqa: F811
):
    _start(client, flow)
    _assert_consistent(session, flow, participants)
    # The confirmation lands between the progress read and the submissions read.
    assert _contradictions(session, flow, participants, lambda: _confirm(client, flow, 1)) == {
        flow.id(1)
    }
    _assert_consistent(session, flow, participants)


def test_a_persistent_contradiction_fails_the_check(
    client,
    session,
    participants,
    flow,
    clock,  # noqa: F811
):
    _start(client, flow)
    _confirm(client, flow, 1)
    _start(client, flow, flow.id(2))
    _assert_consistent(session, flow, participants)
    row = _rows(session)[1]
    row.state, row.ended_at, row.duration_ms = "completed", clock.now(), 0
    session.flush()

    with pytest.raises(AssertionError, match="persistent contradiction"):
        _assert_consistent(session, flow, participants)
