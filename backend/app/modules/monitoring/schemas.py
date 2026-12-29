"""Response DTOs of the Monitoring researcher endpoints (Spec 05 design, "Wire shapes").
Snake_case wire names. The server sends `current`, `unavailable` or `not_applicable` and never
`stale`: keeping an earlier value is the browser's job (MA-1, DG-14). No DTO here has a field
for raw output, partial output or messages.
"""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel

from app.core.ids import EntityId
from app.modules.monitoring.classification import ParticipationState

SourceName = Literal["roster", "labels", "plan", "progress", "submissions"]
InputState = Literal["current", "unavailable", "not_applicable"]
FailureCauseName = Literal[
    "provider_error", "not_supported", "not_recognized", "snapshot_aborted", "partial"
]


class SnapshotDto(BaseModel):
    read_marker: datetime
    consistency: Literal["shared_snapshot", "per_source"]
    note: str | None = None


class SourceStatus(BaseModel):
    source: SourceName
    status: InputState
    read_marker: datetime | None = None
    cause: FailureCauseName | None = None
    # Reads of this source that failed and the reads made, so a partial failure is visible.
    failed_reads: int = 0
    reads: int = 0


class InputStatus(BaseModel):
    status: InputState
    read_marker: datetime | None = None


class LabelDto(BaseModel):
    status: Literal["available", "unavailable", "not_applicable"]
    text: str | None = None


class StateDto(BaseModel):
    value: ParticipationState
    reason: str | None = None
    missing_evidence: list[str] = []
    conflicts: list[str] = []
    possible_read_skew: bool = False


class CountDto(BaseModel):
    kind: Literal["fraction", "submitted_without_plan", "unknown", "dash"]
    confirmed: int | None = None
    planned: int | None = None
    submitted: int | None = None


class RosterRowDto(BaseModel):
    participant_id: EntityId  # route key only, never shown as a label (13.1)
    participant_code: str
    path_id: EntityId | None = None
    path_name: LabelDto
    state: StateDto
    count: CountDto
    indicators: list[Literal["read_problem", "technical_failure"]] = []
    inputs: dict[SourceName, InputStatus]


class SummaryDto(BaseModel):
    # None when the roster is unavailable: unavailable is never rendered as zero.
    counts: dict[ParticipationState, int] | None = None


class CoverageDto(BaseModel):
    complete: bool
    affected_sources: list[SourceName] = []
    integrity_warning: bool = False


class UnmatchedRecordDto(BaseModel):
    """Metadata only. No output, no participant identifier."""

    kind: Literal["submission", "progress", "partial_output"]
    activity_id: EntityId
    submission_id: EntityId | None = None


class OverviewOut(BaseModel):
    experiment_id: EntityId
    release_scope: Literal["minimum", "full"]
    snapshot: SnapshotDto
    sources: list[SourceStatus]
    # None when the roster could not be established. An empty list is a known empty roster.
    rows: list[RosterRowDto] | None = None
    summary: SummaryDto
    coverage: CoverageDto
    unmatched: list[UnmatchedRecordDto] = []
