"""Spec 05 task 3.2 and 3.3 (UT-6, MA-18): status summary, occurrence status, timing and AI
permission view models, under each contract profile. Pure inputs, no database."""

import dataclasses
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest

from app.modules.monitoring.assumptions import CURRENT, DRAFTED, FULL_HISTORY, Capability
from app.modules.monitoring.classification import Classification
from app.modules.monitoring.classification import ParticipationState as S
from app.modules.monitoring.occurrence import (
    MeasurementIndicator,
    OccurrenceEvidence,
    PlanEntry,
    ProgressRowView,
    SubmissionView,
    build_permission,
    build_timing,
    classify_occurrence,
)
from app.modules.monitoring.occurrence import OccurrenceStatus as O
from app.modules.monitoring.summary import StatusSummary, summarize

PROFILES = [CURRENT, DRAFTED, FULL_HISTORY]
A, C1, C2 = uuid4(), uuid4(), uuid4()
T0 = datetime(2027, 1, 5, 10, 0, 0, 123456, tzinfo=UTC)
MEASURED = MeasurementIndicator("measured")


def cls(state: S) -> Classification:
    return Classification(state, 0)


# 3.2 summary -------------------------------------------------------------------------------


@pytest.mark.parametrize("profile", PROFILES, ids=lambda p: p.name)
def test_counts_sum_to_roster_size_and_unknown_is_separate(profile):
    rows = [cls(S.UNKNOWN), cls(S.UNKNOWN), cls(S.IN_PROGRESS), cls(S.UNASSIGNED), cls(S.COMPLETED)]
    summary = summarize(rows)
    assert summary.counts is not None
    assert sum(summary.counts.values()) == len(rows)
    assert summary.counts[S.UNKNOWN] == 2
    assert set(summary.counts) == set(S)
    assert summary.coverage_complete


def test_known_empty_experiment_gives_zero_for_every_state():
    summary = summarize([], roster_known_empty=True)
    assert summary.counts == dict.fromkeys(S, 0)


def test_unavailable_roster_gives_no_counts_never_zeros():
    assert summarize(None).counts is None
    assert not summarize(None).available
    # An empty roster that is not known to be empty is unverified, not zero.
    assert summarize([]).counts is None


def test_partial_source_makes_coverage_incomplete_without_changing_counts():
    summary = summarize([cls(S.COMPLETED)], partial_sources=True)
    assert not summary.coverage_complete
    assert summary.counts[S.COMPLETED] == 1


def test_summary_has_no_total_rate_or_percentage_field():
    names = {f.name for f in dataclasses.fields(StatusSummary)}
    assert names == {"counts", "coverage_complete"}
    assert not {"total", "rate", "percentage", "target", "quota"} & set(dir(StatusSummary))


# 3.3 occurrence status ---------------------------------------------------------------------


def row(state="completed", **over):
    base = dict(
        activity_id=A,
        state=state,
        condition_id=C1,
        started_at=T0,
        ended_at=T0 + timedelta(seconds=5),
        duration_ms=5000,
        measurement=MEASURED,
    )
    return ProgressRowView(**{**base, **over})


def sub(**over):
    base = dict(
        submission_id=uuid4(),
        condition_id=C1,
        submitted_at=T0 + timedelta(seconds=5),
        duration_ms=5000,
    )
    return SubmissionView(**{**base, **over})


def evidence(profile, rows=(), subs=(), *, progress_ok=True, submissions_ok=True, clean=True):
    return OccurrenceEvidence(
        A,
        tuple(rows),
        tuple(subs),
        progress_ok,
        progress_ok and clean and profile.has(Capability.PROGRESS_COMPLETENESS),
        submissions_ok,
    )


# (id, builder kwargs, expected status per "complete" capability: without, with)
STATUS_CASES = [
    ("no_row_nothing_else", dict(), (O.START_NOT_ESTABLISHED, O.NOT_STARTED)),
    (
        "no_row_submissions_unavailable",
        dict(submissions_ok=False),
        (O.START_NOT_ESTABLISHED, O.START_NOT_ESTABLISHED),
    ),
    (
        "no_row_progress_failed",
        dict(progress_ok=False),
        (O.START_NOT_ESTABLISHED, O.START_NOT_ESTABLISHED),
    ),
    ("no_row_not_clean", dict(clean=False), (O.START_NOT_ESTABLISHED, O.START_NOT_ESTABLISHED)),
    (
        "no_row_but_submission",
        dict(subs=[sub()]),
        (O.START_NOT_ESTABLISHED, O.CONFLICTING),
    ),
    ("in_progress", dict(rows=[row("in_progress")]), (O.IN_PROGRESS,) * 2),
    ("completed", dict(rows=[row()], subs=[sub()]), (O.COMPLETED,) * 2),
    ("completed_submissions_unread", dict(rows=[row()], submissions_ok=False), (O.COMPLETED,) * 2),
    ("completed_without_submission", dict(rows=[row()]), (O.CONFLICTING,) * 2),
    (
        "submission_for_in_progress_row",
        dict(rows=[row("in_progress")], subs=[sub()]),
        (O.CONFLICTING,) * 2,
    ),
    ("timed_out", dict(rows=[row("timed_out")]), (O.TIMED_OUT,) * 2),
    ("incomplete", dict(rows=[row("incomplete")]), (O.INCOMPLETE,) * 2),
    ("failed", dict(rows=[row("failed")]), (O.TECHNICAL_FAILURE,) * 2),
    ("provider_not_started_row", dict(rows=[row("not_started")]), (O.CONFLICTING,) * 2),
    ("unrecognized_state", dict(rows=[row("paused")]), (O.CONFLICTING,) * 2),
    ("duplicate_rows", dict(rows=[row(), row()], subs=[sub()]), (O.CONFLICTING,) * 2),
]


@pytest.mark.parametrize("profile", PROFILES, ids=lambda p: p.name)
@pytest.mark.parametrize(
    "kwargs,expected", [c[1:] for c in STATUS_CASES], ids=[c[0] for c in STATUS_CASES]
)
def test_occurrence_status_under_every_profile(profile, kwargs, expected):
    complete = profile.has(Capability.PROGRESS_COMPLETENESS)
    result = classify_occurrence(evidence(profile, **kwargs))
    assert result.status is expected[1 if complete else 0]


def test_eight_distinct_statuses_with_no_two_merged():
    assert len({s.value for s in O}) == len(list(O)) == 8


@pytest.mark.parametrize(
    "kwargs",
    [dict(rows=[row("failed")], subs=[sub()]), dict(rows=[row("failed"), row()], subs=[])],
    ids=["with_submission", "duplicate_rows"],
)
def test_conflicting_evidence_keeps_the_recorded_technical_failure(kwargs):
    result = classify_occurrence(evidence(DRAFTED, **kwargs))
    assert result.status is O.CONFLICTING and result.technical_failure


@pytest.mark.parametrize("rows", [[row()], []], ids=["completed_row", "no_row"])
@pytest.mark.parametrize("profile", [CURRENT, DRAFTED], ids=lambda p: p.name)
def test_distinct_confirmations_make_the_occurrence_conflicting(profile, rows):
    result = classify_occurrence(evidence(profile, rows=rows, subs=[sub(), sub()]))
    assert result.status is O.CONFLICTING


def test_repeated_delivery_leaves_the_occurrence_completed():
    once = sub()
    result = classify_occurrence(evidence(DRAFTED, rows=[row()], subs=[once, once]))
    assert result.status is O.COMPLETED


def test_a_second_confirmation_that_fails_the_match_still_makes_the_occurrence_conflicting():
    matched_only = evidence(DRAFTED, rows=[row()], subs=[sub()])
    result = classify_occurrence(dataclasses.replace(matched_only, confirmations_conflict=True))
    assert result.status is O.CONFLICTING


def test_failure_of_one_occurrence_leaves_another_confirmed_submission_unchanged():
    failed = classify_occurrence(evidence(DRAFTED, rows=[row("failed")]))
    other = classify_occurrence(evidence(DRAFTED, rows=[row()], subs=[sub()]))
    assert failed.technical_failure and failed.status is O.TECHNICAL_FAILURE
    assert other.status is O.COMPLETED and not other.technical_failure


# 3.3 timing --------------------------------------------------------------------------------


def timing(profile=DRAFTED, **kwargs):
    ev = evidence(profile, **kwargs)
    return build_timing(ev, classify_occurrence(ev).status)


def test_recorded_values_are_kept_with_their_source_and_not_recomputed():
    view = timing(rows=[row(duration_ms=4321)], subs=[sub(duration_ms=4321)])
    assert view.marker == "values"
    assert view.time_zone == "UTC"
    by_field = {(v.field, v.source): v.value for v in view.values}
    assert by_field[("started_at", "get_progress")] == T0  # microseconds are kept
    assert by_field[("duration_ms", "get_progress")] == 4321
    assert by_field[("submitted_at", "list_submissions")] == T0 + timedelta(seconds=5)
    assert not view.durations_differ


def test_a_measured_zero_stays_a_value():
    view = timing(rows=[row(duration_ms=0, ended_at=T0)], subs=[sub(duration_ms=0)])
    zeros = [v for v in view.values if v.field == "duration_ms"]
    assert [v.value for v in zeros] == [0, 0]
    assert not any(v.invalid for v in zeros)


def test_missing_duration_is_absent_never_zero():
    view = timing(
        rows=[
            row(
                "in_progress",
                ended_at=None,
                duration_ms=None,
                measurement=MeasurementIndicator("in_progress"),
            )
        ]
    )
    assert view.marker == "measurement_in_progress"
    assert all(v.field != "duration_ms" for v in view.values)


def test_unavailable_measurement_carries_runtimes_cause_or_none():
    with_cause = MeasurementIndicator("unavailable", "clock_interrupted")
    assert timing(rows=[row(duration_ms=None, measurement=with_cause)]).cause == "clock_interrupted"
    view = timing(rows=[row(duration_ms=None, measurement=MeasurementIndicator("unavailable"))])
    assert (view.marker, view.cause) == ("unavailable", None)


@pytest.mark.parametrize("profile", PROFILES, ids=lambda p: p.name)
def test_absent_row_markers_follow_the_completeness_guarantee(profile):
    complete = profile.has(Capability.PROGRESS_COMPLETENESS)
    view = timing(profile)
    assert view.marker == ("yet_to_start" if complete else "start_not_established")
    assert view.values == ()


def test_read_failure_is_its_own_marker():
    assert timing(progress_ok=False).marker == "read_failed"


def test_negative_duration_and_end_before_start_are_shown_unchanged_with_invalid_marker():
    neg = timing(rows=[row(duration_ms=-5)], subs=[sub()])
    assert [
        v.value for v in neg.values if v.source == "get_progress" and v.field == "duration_ms"
    ] == [-5]
    assert any(v.invalid for v in neg.values if v.field == "duration_ms" and v.value == -5)
    assert (
        classify_occurrence(evidence(DRAFTED, rows=[row(duration_ms=-5)], subs=[sub()])).status
        is O.COMPLETED
    )
    swapped = timing(rows=[row(started_at=T0, ended_at=T0 - timedelta(seconds=1))], subs=[sub()])
    flagged = {v.field for v in swapped.values if v.invalid}
    assert flagged == {"started_at", "ended_at"}


def test_conflicting_durations_are_both_shown_and_not_reconciled():
    view = timing(rows=[row(duration_ms=5000)], subs=[sub(duration_ms=5001)])
    assert view.durations_differ
    assert sorted((v.source, v.value) for v in view.values if v.field == "duration_ms") == [
        ("get_progress", 5000),
        ("list_submissions", 5001),
    ]


def test_submitted_at_and_ended_at_that_differ_are_not_a_conflict():
    view = timing(rows=[row()], subs=[sub(submitted_at=T0 + timedelta(seconds=6))])
    assert not view.durations_differ


# 3.3 permission ----------------------------------------------------------------------------


@pytest.mark.parametrize("allowed", [True, False])
def test_permission_is_the_plan_entry_assigned_access(allowed):
    view = build_permission(PlanEntry(C1, allowed), C1)
    assert view.status == ("allowed" if allowed else "not_allowed")
    assert view.experienced_condition_established is True


def test_permission_is_unavailable_without_a_plan_entry_and_never_inferred():
    assert build_permission(None, C1).status == "unavailable"
    assert build_permission(None, None).status == "unavailable"


def test_permission_under_a_differing_experienced_condition_is_not_established():
    view = build_permission(PlanEntry(C1, True), C2)
    assert view.status == "allowed"  # still the planned permission, as planned
    assert view.experienced_condition_established is False


def test_permission_without_an_experienced_condition_has_nothing_to_compare():
    assert build_permission(PlanEntry(C1, False), None).experienced_condition_established is None
