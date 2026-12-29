"""Pure occurrence status, timing and AI permission view models (Spec 05 design, "Occurrence
status", "Outputs and timing", "AI permission and recorded use").

No database, HTTP or clock access. Times are the recorded server values with their source
operation: nothing is recomputed, rounded, adjusted or replaced by zero, and a measured zero stays
a value. A missing value is classified, never filled in. The occurrence status is independent of
the participation state, and a technical failure is a separate fact.
"""

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from typing import Literal
from uuid import UUID

from app.modules.monitoring.classification import RECOGNIZED_STATES

PROGRESS_SOURCE = "get_progress"
SUBMISSIONS_SOURCE = "list_submissions"


class OccurrenceStatus(StrEnum):
    NOT_STARTED = "not_started"
    START_NOT_ESTABLISHED = "start_not_established"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    TIMED_OUT = "timed_out"
    INCOMPLETE = "incomplete"
    TECHNICAL_FAILURE = "technical_failure"
    CONFLICTING = "conflicting"


_STATE_TO_STATUS = {
    "in_progress": OccurrenceStatus.IN_PROGRESS,
    "completed": OccurrenceStatus.COMPLETED,
    "timed_out": OccurrenceStatus.TIMED_OUT,
    "incomplete": OccurrenceStatus.INCOMPLETE,
    "failed": OccurrenceStatus.TECHNICAL_FAILURE,
}


@dataclass(frozen=True)
class MeasurementIndicator:
    status: Literal["measured", "in_progress", "unavailable"]
    cause: str | None = None  # only Runtime's documented cause, never an explanation of ours


@dataclass(frozen=True)
class ProgressRowView:
    """One `get_progress` row of the occurrence, with the recorded values as delivered."""

    activity_id: UUID
    state: str
    condition_id: UUID | None
    started_at: datetime | None
    ended_at: datetime | None
    duration_ms: int | None
    measurement: MeasurementIndicator


@dataclass(frozen=True)
class SubmissionView:
    submission_id: UUID
    condition_id: UUID | None
    submitted_at: datetime
    duration_ms: int


@dataclass(frozen=True)
class OccurrenceEvidence:
    """What was read for one planned occurrence. `rows` and `submissions` hold only records that
    passed scope and matching. `progress_ok` and `submissions_ok` say whether the reads
    succeeded, and `progress_complete` is a complete, clean progress read under a completeness
    guarantee. `confirmations_conflict` is this activity's membership in
    `evidence.conflicting_confirmations`: it is computed from every in-scope submission, because
    a second confirmation that fails the match is not in `submissions`."""

    activity_id: UUID
    rows: tuple[ProgressRowView, ...]
    submissions: tuple[SubmissionView, ...]
    progress_ok: bool
    progress_complete: bool
    submissions_ok: bool
    confirmations_conflict: bool = False


@dataclass(frozen=True)
class OccurrenceClassification:
    status: OccurrenceStatus
    # A failure of one occurrence is its own indicator. It changes no state and no count.
    technical_failure: bool = False


def classify_occurrence(ev: OccurrenceEvidence) -> OccurrenceClassification:
    # A recorded failure is a separate fact, so conflicting evidence never hides it.
    return OccurrenceClassification(
        _occurrence_status(ev), technical_failure=any(r.state == "failed" for r in ev.rows)
    )


def _occurrence_status(ev: OccurrenceEvidence) -> OccurrenceStatus:
    # Repeated delivery carries one submission id and is no conflict.
    if ev.confirmations_conflict or len({s.submission_id for s in ev.submissions}) > 1:
        return OccurrenceStatus.CONFLICTING
    if not ev.rows:
        if ev.submissions:  # a verified confirmed submission without a row
            # Without a complete read a missing row proves nothing: no contradiction is invented.
            return (
                OccurrenceStatus.CONFLICTING
                if ev.progress_complete
                else OccurrenceStatus.START_NOT_ESTABLISHED
            )
        if ev.progress_ok and ev.progress_complete and ev.submissions_ok:
            return OccurrenceStatus.NOT_STARTED
        return OccurrenceStatus.START_NOT_ESTABLISHED
    if len(ev.rows) > 1 or ev.rows[0].state not in RECOGNIZED_STATES:
        return OccurrenceStatus.CONFLICTING
    state = ev.rows[0].state
    # A completed row needs its confirmed submission, and a submission needs a completed row.
    if ev.submissions_ok and (state == "completed") != bool(ev.submissions):
        return OccurrenceStatus.CONFLICTING
    return _STATE_TO_STATUS[state]


TimingMarker = Literal[
    "values",
    "yet_to_start",
    "measurement_in_progress",
    "unavailable",
    "start_not_established",
    "read_failed",
]


@dataclass(frozen=True)
class TimedValue:
    field: Literal["started_at", "ended_at", "submitted_at", "duration_ms"]
    value: datetime | int
    source: str
    unit: Literal["iso8601_utc", "ms"]
    invalid: bool = False


@dataclass(frozen=True)
class TimingView:
    marker: TimingMarker
    cause: str | None = None
    values: tuple[TimedValue, ...] = ()
    # Two values for one measurement are both shown with their sources and never reconciled.
    durations_differ: bool = False
    time_zone: str = "UTC"


def build_timing(ev: OccurrenceEvidence, status: OccurrenceStatus) -> TimingView:
    row = ev.rows[0] if len(ev.rows) == 1 else None
    values: list[TimedValue] = []
    if row is not None:
        values += _row_values(row)
    for s in ev.submissions:
        values.append(TimedValue("submitted_at", s.submitted_at, SUBMISSIONS_SOURCE, "iso8601_utc"))
        values.append(
            TimedValue("duration_ms", s.duration_ms, SUBMISSIONS_SOURCE, "ms", s.duration_ms < 0)
        )
    durations = {v.value for v in values if v.field == "duration_ms"}
    differ = len(durations) > 1
    cause: str | None = None
    if not ev.progress_ok:
        marker: TimingMarker = "read_failed"
    elif row is None:
        marker = {
            OccurrenceStatus.NOT_STARTED: "yet_to_start",
            OccurrenceStatus.START_NOT_ESTABLISHED: "start_not_established",
        }.get(status, "unavailable")
    elif row.measurement.status == "in_progress":
        marker = "measurement_in_progress"
    elif row.measurement.status == "unavailable":
        marker, cause = "unavailable", row.measurement.cause
    else:
        marker = "values"
    return TimingView(marker, cause, tuple(values), differ)


def _row_values(row: ProgressRowView) -> list[TimedValue]:
    out: list[TimedValue] = []
    reversed_times = (
        row.started_at is not None and row.ended_at is not None and row.ended_at < row.started_at
    )
    if row.started_at is not None:
        out.append(
            TimedValue("started_at", row.started_at, PROGRESS_SOURCE, "iso8601_utc", reversed_times)
        )
    if row.ended_at is not None:
        out.append(
            TimedValue("ended_at", row.ended_at, PROGRESS_SOURCE, "iso8601_utc", reversed_times)
        )
    if row.duration_ms is not None:  # a measured zero is a value
        out.append(
            TimedValue("duration_ms", row.duration_ms, PROGRESS_SOURCE, "ms", row.duration_ms < 0)
        )
    return out


@dataclass(frozen=True)
class PlanEntry:
    """The plan entry of an occurrence, resolved by the caller under the reference Runtime
    recorded, otherwise under the assignment's."""

    condition_id: UUID
    ai_access_allowed: bool


@dataclass(frozen=True)
class PermissionView:
    status: Literal["allowed", "not_allowed", "unavailable"]
    # Always the assigned access. It is not evidence of use and is never inferred.
    experienced_condition_established: bool | None = None  # None when there is nothing to compare


def build_permission(
    entry: PlanEntry | None, experienced_condition_id: UUID | None
) -> PermissionView:
    if entry is None:
        return PermissionView("unavailable")
    status = "allowed" if entry.ai_access_allowed else "not_allowed"
    if experienced_condition_id is None:
        return PermissionView(status)
    # A differing experienced condition leaves the planned permission as planned only.
    return PermissionView(status, experienced_condition_id == entry.condition_id)
