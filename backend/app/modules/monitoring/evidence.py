"""Pure evidence decisions for Runtime records (Spec 05 design, evidence model).

No I/O. Scope, binding and the full configuration match are separate steps: scope is decided
before anything is derived from a record, and `full_match` is the only code that grants plan
credit. Records are never correlated by participant code text, display name or list position.
"""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from typing import Literal
from uuid import UUID


class Scope(StrEnum):
    IN_SCOPE = "in_scope"
    EXCLUDED = "excluded"


class RunRecordClass(StrEnum):
    EXCLUDED = "excluded"  # generic integrity warning only, never counted or shown
    UNMATCHED = "unmatched"  # experiment-level section, metadata only, never counted
    MATCHED = "matched"  # full match against a planned occurrence
    MISMATCHED_SUBMISSION = "mismatched_submission"  # shown beside the assignment, never counted
    VERIFIED_SUBMITTED_OCCURRENCE = "verified_submitted_occurrence"  # no plan, counted as submitted
    OCCURRENCE_EVIDENCE = "occurrence_evidence"  # no plan, progress or partial output


@dataclass(frozen=True)
class Binding:
    experiment_id: UUID
    participant_id: UUID | None  # None only for the bulk submissions read of L1


@dataclass(frozen=True)
class RunRecord:
    """A Runtime record as read from the provider, with its recorded (experienced) configuration."""

    kind: Literal["submission", "progress", "partial_output"]
    experiment_id: UUID | None
    participant_id: UUID
    path_id: UUID | None
    definition_ref: str | None
    activity_id: UUID
    task_variant_id: UUID | None
    condition_id: UUID | None
    submission_id: UUID | None = None
    state: str | None = None  # progress rows only
    # Times of the record: metadata for the unmatched section, never output (12.4).
    started_at: datetime | None = None
    ended_at: datetime | None = None
    submitted_at: datetime | None = None
    duration_ms: int | None = None


@dataclass(frozen=True)
class RosterRow:
    """The assignment as supplied by Participants, independent of Runtime."""

    participant_id: UUID
    experiment_id: UUID
    path_id: UUID | None
    definition_ref: str | None


@dataclass(frozen=True)
class PlannedOccurrence:
    """One position of the resolved plan. A variant at several positions is several occurrences."""

    activity_id: UUID
    task_variant_id: UUID
    condition_id: UUID


def runtime_scope(rec: RunRecord, binding: Binding) -> Scope:
    # A missing experiment id is never rescued by roster membership.
    if rec.experiment_id != binding.experiment_id:
        return Scope.EXCLUDED
    # Another roster member's record is never attached to this participant.
    if binding.participant_id is not None and rec.participant_id != binding.participant_id:
        return Scope.EXCLUDED
    return Scope.IN_SCOPE


def full_match(rec: RunRecord, row: RosterRow, planned: PlannedOccurrence | None) -> bool:
    return (
        planned is not None
        and rec.participant_id == row.participant_id
        and rec.experiment_id == row.experiment_id
        and rec.path_id == row.path_id
        and rec.definition_ref == row.definition_ref
        and rec.activity_id == planned.activity_id
        and rec.task_variant_id == planned.task_variant_id
        and rec.condition_id == planned.condition_id
    )


def _consistent_with_row(rec: RunRecord, row: RosterRow) -> bool:
    # A row without a path or reference cannot verify anything.
    return (
        row.path_id is not None
        and row.definition_ref is not None
        and rec.path_id == row.path_id
        and rec.definition_ref == row.definition_ref
    )


def classify_runtime_record(
    rec: RunRecord,
    binding: Binding,
    row: RosterRow | None,
    plan: dict[UUID, PlannedOccurrence] | None,
) -> RunRecordClass:
    """Decision table for Runtime records. `plan` maps `activity_id` to its planned occurrence,
    resolved under the stored roster reference, or is None when the plan is unavailable.
    """
    if runtime_scope(rec, binding) is Scope.EXCLUDED:
        return RunRecordClass.EXCLUDED
    if row is None or row.participant_id != rec.participant_id:
        return RunRecordClass.UNMATCHED  # in scope, participant not on the roster
    if plan is not None:
        if full_match(rec, row, plan.get(rec.activity_id)):
            return RunRecordClass.MATCHED
        if rec.kind == "submission":
            return RunRecordClass.MISMATCHED_SUBMISSION
        return RunRecordClass.UNMATCHED  # progress or partial output that fails the match
    if not _consistent_with_row(rec, row):
        return RunRecordClass.UNMATCHED
    if rec.kind == "submission":
        return RunRecordClass.VERIFIED_SUBMITTED_OCCURRENCE
    return RunRecordClass.OCCURRENCE_EVIDENCE


@dataclass(frozen=True)
class Partition:
    """Records sorted by decision-table outcome. Excluded records are reduced to a flag so that
    no content or identifier of an out-of-scope record can reach a response."""

    matched: tuple[RunRecord, ...]
    mismatched_submissions: tuple[RunRecord, ...]
    unmatched: tuple[RunRecord, ...]
    submitted_without_plan: tuple[RunRecord, ...]
    occurrence_evidence: tuple[RunRecord, ...]
    integrity_warning: bool


def partition_records(
    records: list[RunRecord],
    binding: Binding,
    rows: dict[UUID, RosterRow],
    plans: dict[UUID, dict[UUID, PlannedOccurrence] | None],
) -> Partition:
    """`rows` and `plans` are keyed by participant id. A participant with no entry is not on the
    roster, and a missing plan is an unavailable plan."""
    buckets: dict[RunRecordClass, list[RunRecord]] = {c: [] for c in RunRecordClass}
    warning = False
    for rec in records:
        cls = classify_runtime_record(
            rec, binding, rows.get(rec.participant_id), plans.get(rec.participant_id)
        )
        if cls is RunRecordClass.EXCLUDED:
            warning = True
            continue
        buckets[cls].append(rec)
    return Partition(
        matched=tuple(buckets[RunRecordClass.MATCHED]),
        mismatched_submissions=tuple(buckets[RunRecordClass.MISMATCHED_SUBMISSION]),
        unmatched=tuple(buckets[RunRecordClass.UNMATCHED]),
        submitted_without_plan=tuple(buckets[RunRecordClass.VERIFIED_SUBMITTED_OCCURRENCE]),
        occurrence_evidence=tuple(buckets[RunRecordClass.OCCURRENCE_EVIDENCE]),
        integrity_warning=warning,
    )


def plan_free_conflicts(
    progress: list[RunRecord], submissions: list[RunRecord], *, progress_complete: bool
) -> frozenset[UUID]:
    """Activity ids whose Runtime rows and submissions contradict each other, with no plan credit.
    A submission with no progress row is a conflict, never "not started". Without a complete
    progress read a missing row proves nothing, so it is not reported."""
    rows = {r.activity_id: r for r in progress}
    submitted = {s.activity_id for s in submissions}
    missing_row = {a for a in submitted if a not in rows} if progress_complete else set()
    not_completed = {a for a in submitted if a in rows and rows[a].state != "completed"}
    completed_without_submission = {
        a for a, r in rows.items() if r.state == "completed" and a not in submitted
    }
    return frozenset(missing_row | not_completed | completed_without_submission)


def conflicting_confirmations(submissions: Iterable[RunRecord]) -> frozenset[UUID]:
    """Activity ids of one participant with more than one distinct confirmation, or whose
    confirmations record different configurations. Runtime allows one confirmed submission per
    activity, so either breaks the invariant, whether or not the records match the plan. Repeated
    delivery of the same record is not a violation."""
    distinct = {
        (s.activity_id, s.submission_id, _configuration(s), s.path_id, s.definition_ref)
        for s in submissions
    }
    activities = [key[0] for key in distinct]
    return frozenset(a for a in activities if activities.count(a) > 1)


def configuration_disagreements(
    progress: list[RunRecord], submissions: list[RunRecord]
) -> frozenset[UUID]:
    """Activity ids whose row and confirmed submission record a different variant or condition.
    Both are Runtime evidence, so no plan is needed."""
    recorded = {r.activity_id: _configuration(r) for r in progress}
    return frozenset(
        s.activity_id
        for s in submissions
        if s.activity_id in recorded and recorded[s.activity_id] != _configuration(s)
    )


def _configuration(rec: RunRecord) -> tuple[UUID | None, UUID | None]:
    return (rec.task_variant_id, rec.condition_id)


@dataclass(frozen=True)
class Counts:
    """None means unknown. It is never rendered or compared as zero."""

    planned: int | None
    confirmed: int | None
    submitted_without_plan: int | None
    show_fraction: bool
    repeated_submission_ids: frozenset[UUID]


def compute_counts(
    binding: Binding,
    row: RosterRow | None,
    plan: dict[UUID, PlannedOccurrence] | None,
    submissions: list[RunRecord] | None,
) -> Counts:
    """`submissions` is None when the submissions read failed. Counting never assigns a state."""
    if row is None or row.path_id is None:  # not on the roster, or unassigned
        return Counts(None, None, None, False, frozenset())
    if submissions is None:
        planned = len(plan) if plan else None
        return Counts(planned, None, None, False, frozenset())
    # Only confirmed submissions of this participant in this experiment are considered; progress
    # and partial_output rows never earn credit, and foreign ids must not reach the result.
    submissions = [
        s
        for s in submissions
        if s.kind == "submission"
        and runtime_scope(s, binding) is Scope.IN_SCOPE
        and s.participant_id == row.participant_id
    ]
    ids = [s.submission_id for s in submissions if s.submission_id is not None]
    repeated = {i for i in ids if ids.count(i) > 1}
    classes = [(s, classify_runtime_record(s, binding, row, plan)) for s in submissions]
    if plan is None:
        distinct = {
            s.activity_id for s, c in classes if c is RunRecordClass.VERIFIED_SUBMITTED_OCCURRENCE
        }
        return Counts(None, None, len(distinct), False, frozenset(repeated))
    confirmed = {s.activity_id for s, c in classes if c is RunRecordClass.MATCHED}
    planned = len(plan) if plan else None  # an empty plan is unknown, never 0 of 0
    return Counts(planned, len(confirmed), None, planned is not None, frozenset(repeated))
