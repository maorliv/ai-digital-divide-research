"""Response DTOs of the Monitoring researcher endpoints (Spec 05 design, "Wire shapes").
Snake_case wire names. The server sends `current`, `unavailable` or `not_applicable` and never
`stale`: keeping an earlier value is the browser's job (MA-1, DG-14). The overview and its unmatched
section carry no raw output, partial output or messages. Only the participant detail DTOs carry
raw output (`SubmissionOutDto`) and partial output (`PartialOutputDto`), as stored.
"""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel

from app.core.ids import EntityId
from app.modules.monitoring.classification import ParticipationState
from app.modules.monitoring.messages import MessageClass

SourceName = Literal["roster", "labels", "plan", "progress", "submissions"]
InputState = Literal["current", "unavailable", "not_applicable"]
FailureCauseName = Literal[
    "provider_error",
    "not_supported",
    "not_recognized",
    "snapshot_aborted",
    "partial",
    "no_reference",
    "ambiguous_reference",
]


class SnapshotDto(BaseModel):
    read_marker: datetime
    consistency: Literal["shared_snapshot", "per_source"]
    note: str | None = None
    # Echo of the generation the client sent, so the client can discard a late response (11.10).
    request_generation: int | None = None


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
    message_class: MessageClass | None = None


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


class MessageDto(BaseModel):
    """The class of one message the interface shows. It is a code only, never a sentence."""

    message_class: MessageClass
    source: SourceName | None = None
    participant_id: EntityId | None = None
    activity_id: EntityId | None = None


class NamedId(BaseModel):
    """An identifier with its display name by identifier. An unavailable name is stated."""

    id: EntityId
    name: LabelDto


class PlannedConfigDto(BaseModel):
    task: NamedId
    task_variant: NamedId
    condition: NamedId
    ai_access_allowed: bool


class ExperiencedConfigDto(BaseModel):
    """What Runtime recorded for the occurrence. Never replaced by the plan."""

    experiment_id: EntityId | None = None
    path_id: EntityId | None = None
    definition_ref: EntityId | None = None
    task_variant: NamedId | None = None
    condition: NamedId | None = None


class UnmatchedRecordDto(BaseModel):
    """Metadata only: kind, recorded configuration, times and `duration_ms`. No output and no
    participant identifier. It belongs to the experiment section of the overview (12.4)."""

    kind: Literal["submission", "progress", "partial_output"]
    activity_id: EntityId
    submission_id: EntityId | None = None
    experienced: ExperiencedConfigDto
    started_at: datetime | None = None
    ended_at: datetime | None = None
    submitted_at: datetime | None = None
    duration_ms: int | None = None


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
    messages: list[MessageDto] = []


class PlanDto(BaseModel):
    status: Literal["resolved", "unavailable", "not_applicable"]
    cause: (
        Literal[
            "not_authorized",
            "no_reference",
            "provider_error",
            "not_recognized",
            "ambiguous_reference",
        ]
        | None
    ) = None
    # Where the definition reference came from. Stated when it is not the assignment's (3.11).
    reference_source: Literal["assignment", "runtime_records"] | None = None
    definition_ref: EntityId | None = None


OutputPresence = Literal["present", "none_recorded", "unavailable"]


class SubmissionOutDto(BaseModel):
    """A confirmed submission. `raw_output` is the stored text, unchanged (8.4)."""

    submission_id: EntityId
    submitted_at: datetime
    duration_ms: int
    raw_output: str
    # The same submission id returned more than once (duplicate delivery or retry).
    repeated: bool = False


class PartialOutputDto(BaseModel):
    """Saved partial text. It is not a submission and is never counted (8.3)."""

    text: str


class TimedValueDto(BaseModel):
    field: Literal["started_at", "ended_at", "submitted_at", "duration_ms"]
    value: datetime | int
    source: str
    unit: Literal["iso8601_utc", "ms"]
    invalid: bool = False


class TimingDto(BaseModel):
    marker: Literal[
        "values",
        "yet_to_start",
        "measurement_in_progress",
        "unavailable",
        "start_not_established",
        "read_failed",
    ]
    cause: str | None = None
    values: list[TimedValueDto] = []
    durations_differ: bool = False
    time_zone: str = "UTC"


class PermissionDto(BaseModel):
    """The assigned access of the plan entry. It is not evidence of use."""

    status: Literal["allowed", "not_allowed", "unavailable"]
    experienced_condition_established: bool | None = None
    chat_available: bool = False


class OccurrenceDto(BaseModel):
    activity_id: EntityId
    position: int | None = None
    planned: PlannedConfigDto | None = None
    experienced: ExperiencedConfigDto | None = None
    status: Literal[
        "not_started",
        "start_not_established",
        "in_progress",
        "completed",
        "timed_out",
        "incomplete",
        "technical_failure",
        "conflicting",
    ]
    timing: TimingDto
    submissions: list[SubmissionOutDto] = []
    submissions_state: OutputPresence
    partial_output: PartialOutputDto | None = None
    partial_output_state: OutputPresence
    technical_failure: bool = False
    permission: PermissionDto
    inputs: dict[SourceName, InputStatus]


class RecordedSubmissionDto(BaseModel):
    """A confirmed submission shown outside the plan, with the configuration Runtime recorded."""

    activity_id: EntityId
    submission: SubmissionOutDto
    experienced: ExperiencedConfigDto


class ParticipantDetailOut(BaseModel):
    experiment_id: EntityId
    participant_id: EntityId
    release_scope: Literal["minimum", "full"]
    snapshot: SnapshotDto
    sources: list[SourceStatus]
    # None when the roster could not be read, so membership is not established.
    participant: RosterRowDto | None = None
    plan: PlanDto
    occurrences: list[OccurrenceDto] | None = None
    # Submissions that fail the plan match: shown beside the assignment, never counted (MC-23).
    mismatched_submissions: list[RecordedSubmissionDto] = []
    # Shown without a plan when it is unavailable (3.15).
    submitted_without_plan: list[RecordedSubmissionDto] = []
    coverage: CoverageDto
    messages: list[MessageDto] = []


# ---- Full V1 conversation history (L3) ----

HistorySourceName = Literal["roster", "plan", "progress", "submissions", "interactions"]
HistoryReason = Literal[
    "guarantees_absent",
    "link_check_unavailable",
    "ambiguous_confirmations",
    "tainted_read",
    "not_decidable",
]


class HistorySourceStatus(BaseModel):
    source: HistorySourceName
    status: InputState
    read_marker: datetime | None = None
    cause: FailureCauseName | None = None


class HistoryMessageDto(BaseModel):
    """One recorded message, exactly as persisted. Never stated as received, shown or read."""

    interaction_id: EntityId
    sequence: int
    sender: Literal["participant", "assistant"]
    content: str
    created_at: datetime
    # True only under the pairing guarantee, for a participant message with no recorded assistant
    # message directly after it. It states a missing record, never a failure or a receipt (16.12).
    unanswered: bool = False


class UnmatchedMessageDto(BaseModel):
    """A message that matches no verified occurrence of the participant: metadata only, with no
    content and no activity identifier."""

    sequence: int
    sender: Literal["participant", "assistant"]
    created_at: datetime


class OccurrenceHistoryDto(BaseModel):
    activity_id: EntityId
    position: int | None = None
    verification: Literal["verified", "not_verifiable"]
    # `not_read` only when the history is withheld before the records are read.
    read_status: Literal["succeeded", "failed", "not_read"]
    reason: HistoryReason | None = None
    # MC-21 messages present, MC-3 verified empty, MC-2 failed read, MC-4 cannot be verified.
    message_class: MessageClass
    # Only for a verified group that was read successfully and is not tainted.
    message_count: int | None = None
    messages: list[HistoryMessageDto] = []


class HistoryOut(BaseModel):
    experiment_id: EntityId
    participant_id: EntityId
    release_scope: Literal["minimum", "full"]
    snapshot: SnapshotDto
    sources: list[HistorySourceStatus]
    # False when the roster could not establish membership: then nothing is verified or shown.
    participant_verified: bool
    # None when the participant could not be verified, so no occurrence is known.
    occurrences: list[OccurrenceHistoryDto] | None = None
    unmatched_messages: list[UnmatchedMessageDto] = []
    integrity_warning: bool = False
    messages: list[MessageDto] = []
