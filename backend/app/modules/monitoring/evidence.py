"""Pure evidence decisions for Runtime records (Spec 05 design, evidence model).

No I/O. Scope, binding and the full configuration match are separate steps: scope is decided
before anything is derived from a record, and `full_match` is the only code that grants plan
credit. Records are never correlated by participant code text, display name or list position.
"""

from dataclasses import dataclass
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
