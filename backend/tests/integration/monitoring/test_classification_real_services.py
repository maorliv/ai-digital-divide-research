# ruff: noqa: F811  (imported pytest fixtures are re-declared as test arguments)
"""Participation classification fed by the real Runtime, Participants and Experiments services on
a committed PostgreSQL database (Spec 05 task 3.1, UT-1). The adapters here only reshape the
providers' DTOs into the pure inputs; Monitoring's own gateway wiring belongs to a later batch."""

import uuid
from datetime import UTC, datetime, timedelta

import pytest

from app.modules.experiments import service as real_experiments
from app.modules.monitoring.assumptions import CURRENT, DRAFTED, FULL_HISTORY, ContractProfile
from app.modules.monitoring.classification import (
    ParticipantEvidence,
    ProgressRead,
    classify_participation,
)
from app.modules.monitoring.classification import ParticipationState as S
from app.modules.monitoring.evidence import PlannedOccurrence, RosterRow, RunRecord
from app.modules.monitoring.occurrence import (
    MeasurementIndicator,
    OccurrenceEvidence,
    OccurrenceStatus,
    PlanEntry,
    ProgressRowView,
    SubmissionView,
    build_permission,
    build_timing,
    classify_occurrence,
)
from app.modules.monitoring.summary import summarize
from app.modules.participants import service as real_participants
from app.modules.runtime import service as runtime
from app.modules.runtime.service import RuntimeService
from tests.integration.runtime.test_contract_real_providers import (  # noqa: F401  (fixtures)
    Definition,
    _assigned,
    committed_engine,
    db,
    definition,
    new_session,
    real_lock,
)


def _record(dto, kind, participant_id, **extra) -> RunRecord:
    return RunRecord(
        kind=kind,
        experiment_id=dto.experiment_id,
        participant_id=participant_id,
        path_id=dto.path_id,
        definition_ref=dto.definition_ref,
        activity_id=dto.activity_id,
        task_variant_id=dto.task_variant_id,
        condition_id=dto.condition_id,
        **extra,
    )


def _classify(session, definition: Definition, participant_id, profile: ContractProfile):
    """Read through the real services and classify under `profile`."""
    item = next(
        i
        for i in real_participants.list_participants(session, definition.experiment_id)
        if i.participant_id == participant_id
    )
    row = RosterRow(
        item.participant_id, definition.experiment_id, item.assigned_path_id, item.definition_ref
    )
    path = real_experiments.get_execution_path(session, row.path_id, row.definition_ref)
    plan = {
        a.activity_id: PlannedOccurrence(a.activity_id, a.task_variant_id, a.condition_id)
        for a in path.activities
    }
    progress = runtime.get_progress(session, participant_id)
    submissions = runtime.list_submissions(session, definition.experiment_id, participant_id)
    evidence = ParticipantEvidence(
        row=row,
        profile=profile,
        progress=ProgressRead(
            "ok",
            progress.participant_id,
            tuple(
                _record(a, "progress", participant_id, state=a.state) for a in progress.activities
            ),
            progress.session_finished_at,
        ),
        submissions=tuple(
            _record(s, "submission", s.participant_id, submission_id=s.submission_id)
            for s in submissions
        ),
        plan=plan,
    )
    return classify_participation(evidence)


def test_real_providers_walk_one_participant_through_every_reachable_state(
    new_session,
    db,
    definition,
    clock,  # noqa: F811
):
    participant_id = _assigned(db, definition)
    # The real lock stamps wall-clock time, and a finish may not precede it.
    clock.set(datetime.now(UTC) + timedelta(hours=1))
    service = RuntimeService(new_session(), clock, real_participants, real_experiments)

    def states():
        # A new session per read: the readers see only committed data, as in production.
        session = new_session()
        return {
            p.name: _classify(session, definition, participant_id, p)
            for p in (CURRENT, DRAFTED, FULL_HISTORY)
        }

    # Assigned, never started: only a completeness guarantee supports "not started".
    before = states()
    assert before["current"].state is S.UNKNOWN
    assert "progress_completeness" in before["current"].missing
    assert (before["drafted"].state, before["drafted"].rule) == (S.NOT_STARTED, 9)
    assert before["full_history"].state is S.NOT_STARTED

    # The first activity runs.
    first = service.start_current(participant_id, None)
    running = states()
    assert all(c.state is S.IN_PROGRESS and c.rule == 7 for c in running.values())

    # The first activity is confirmed and the second has not started.
    service.submit(participant_id, first.activity_id, uuid.uuid4(), "answer", clock.now())
    between = states()
    assert between["current"].state is S.UNKNOWN
    assert (between["drafted"].state, between["drafted"].rule) == (S.IN_PROGRESS, 8)

    # Both confirmed: the finish value is what supports "completed", under the drafted profiles.
    path = real_experiments.get_execution_path(
        new_session(), definition.path_ids[0], definition.ref
    )
    second = service.start_current(participant_id, path.activities[1].activity_id)
    service.submit(participant_id, second.activity_id, uuid.uuid4(), "answer", clock.now())
    done = states()
    assert done["current"].state is S.UNKNOWN
    assert (done["drafted"].state, done["drafted"].rule) == (S.COMPLETED, 5)
    assert done["full_history"].evidence == ("session_finished_at",)


def test_a_locked_participant_with_no_activity_is_not_inferred_started(
    new_session,
    db,
    definition,
    clock,  # noqa: F811
):
    participant_id = _assigned(db, definition)
    real_participants.lock_assignment(participant_id)
    # The lock exists and nothing else: it is never a start, and silence is read as such only
    # under a completeness guarantee.
    session = new_session()
    assert _classify(session, definition, participant_id, CURRENT).state is S.UNKNOWN
    assert _classify(session, definition, participant_id, DRAFTED).state is S.NOT_STARTED


def test_an_unassigned_participant_is_unassigned_without_a_runtime_read(
    new_session,
    db,
    definition,  # noqa: F811
):
    participant_id = db.participant(definition.experiment_id)
    session = new_session()
    item = next(
        i
        for i in real_participants.list_participants(session, definition.experiment_id)
        if i.participant_id == participant_id
    )
    row = RosterRow(participant_id, definition.experiment_id, item.assigned_path_id, None)
    for profile in (CURRENT, DRAFTED, FULL_HISTORY):
        result = classify_participation(ParticipantEvidence(row, profile, None, None))
        assert result.state is S.UNASSIGNED


@pytest.mark.parametrize("profile", [CURRENT, DRAFTED, FULL_HISTORY], ids=lambda p: p.name)
def test_a_failed_progress_read_is_unknown_under_every_profile(profile):
    row = RosterRow(uuid.uuid4(), uuid.uuid4(), uuid.uuid4(), "ref")
    result = classify_participation(ParticipantEvidence(row, profile, ProgressRead("failed"), ()))
    assert (result.state, result.reason) == (S.UNKNOWN, "progress_read_failed")


def test_real_providers_feed_summary_occurrence_timing_and_permission(
    new_session,
    db,
    definition,
    clock,  # noqa: F811
):
    """Spec 05 tasks 3.2 and 3.3 over the real Runtime, Participants and Experiments services."""
    participant_id = _assigned(db, definition)
    clock.set(datetime.now(UTC) + timedelta(hours=1))
    service = RuntimeService(new_session(), clock, real_participants, real_experiments)
    first = service.start_current(participant_id, None)
    service.submit(participant_id, first.activity_id, uuid.uuid4(), "answer", clock.now())

    session = new_session()
    classified = _classify(session, definition, participant_id, DRAFTED)
    summary = summarize([classified])
    assert summary.counts[S.IN_PROGRESS] == 1 and sum(summary.counts.values()) == 1

    item = next(
        i
        for i in real_participants.list_participants(session, definition.experiment_id)
        if i.participant_id == participant_id
    )
    path = real_experiments.get_execution_path(session, item.assigned_path_id, item.definition_ref)
    progress = runtime.get_progress(session, participant_id)
    submissions = runtime.list_submissions(session, definition.experiment_id, participant_id)
    done = progress.activities[0]
    submitted = [s for s in submissions if s.activity_id == done.activity_id]
    evidence = OccurrenceEvidence(
        done.activity_id,
        (
            ProgressRowView(
                done.activity_id,
                done.state,
                done.condition_id,
                done.started_at,
                done.ended_at,
                done.duration_ms,
                MeasurementIndicator(done.measurement.status, done.measurement.cause),
            ),
        ),
        tuple(
            SubmissionView(s.submission_id, s.condition_id, s.submitted_at, s.duration_ms)
            for s in submitted
        ),
        progress_ok=True,
        progress_complete=True,
        submissions_ok=True,
    )
    result = classify_occurrence(evidence)
    assert result.status is OccurrenceStatus.COMPLETED
    timing = build_timing(evidence, result.status)
    recorded = {(v.field, v.source): v.value for v in timing.values}
    # The values are exactly what the providers recorded.
    assert recorded[("duration_ms", "get_progress")] == done.duration_ms
    assert recorded[("submitted_at", "list_submissions")] == submitted[0].submitted_at
    entry = next(a for a in path.activities if a.activity_id == done.activity_id)
    permission = build_permission(
        PlanEntry(entry.condition_id, entry.ai_access_allowed), done.condition_id
    )
    assert permission.experienced_condition_established is True
    assert permission.status == ("allowed" if entry.ai_access_allowed else "not_allowed")
