"""Pure participation state classification (Spec 05 design, "Participation state precedence").

No database, HTTP or clock access. Rules run in the design's order and the first match wins, so
each participant gets exactly one state with its evidence. A state is never inferred from a lock,
silence, elapsed time, a count, or a failed, incomplete or timed-out occurrence alone: anything
the evidence does not support is `unknown` with the missing evidence named. The earlier state of a
failed progress read is a browser concern and is not produced here (MA-1, DG-14).
"""

from dataclasses import dataclass, replace
from enum import StrEnum
from typing import Literal
from uuid import UUID

from app.modules.monitoring.assumptions import Capability, ContractProfile
from app.modules.monitoring.evidence import (
    Binding,
    PlannedOccurrence,
    RosterRow,
    RunRecord,
    Scope,
    configuration_disagreements,
    conflicting_confirmations,
    full_match,
    plan_free_conflicts,
    runtime_scope,
)

# Runtime states the consumer recognizes. A provider `not_started` row is a conflict, not a state.
RECOGNIZED_STATES = frozenset({"in_progress", "completed", "failed", "incomplete", "timed_out"})
_TERMINAL_NOT_COMPLETED = frozenset({"failed", "incomplete", "timed_out"})


class ParticipationState(StrEnum):
    UNASSIGNED = "unassigned"
    NOT_STARTED = "not_started"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    ENDED_WITHOUT_COMPLETION = "ended_without_completion"
    UNKNOWN = "unknown"


@dataclass(frozen=True)
class ProgressRead:
    """Outcome of the progress call for one participant, as the gateway reported it."""

    status: Literal["ok", "failed", "not_found"]
    # Envelope participant id of a successful read.
    participant_id: UUID | None = None
    rows: tuple[RunRecord, ...] = ()
    session_finished_at: object | None = None


@dataclass(frozen=True)
class ParticipantEvidence:
    """Everything one classification may look at. `None` means the read did not succeed."""

    row: RosterRow
    profile: ContractProfile
    progress: ProgressRead | None
    submissions: tuple[RunRecord, ...] | None
    plan: dict[UUID, PlannedOccurrence] | None = None
    # Participation-level end reported by Runtime (for example a withdrawal). No contract field
    # exists in V1, so this is only ever set by a conforming fake.
    participation_ended: bool = False
    per_source: bool = False


@dataclass(frozen=True)
class Classification:
    state: ParticipationState
    rule: int
    reason: str | None = None
    missing: tuple[str, ...] = ()
    conflicts: tuple[str, ...] = ()
    evidence: tuple[str, ...] = ()
    # Under `per_source` reads a contradiction may be read skew and is stated as such.
    possible_read_skew: bool = False
    # Every planned occurrence has a matching confirmed submission from a successful read.
    all_planned_confirmed: bool = False


def _unknown(
    rule: int, reason: str, missing: list[str], conflicts: list[str] | None = None, skew=False
) -> Classification:
    return Classification(
        ParticipationState.UNKNOWN,
        rule,
        reason,
        missing=tuple(dict.fromkeys(missing)),
        conflicts=tuple(conflicts or ()),
        possible_read_skew=skew,
    )


def _consistent(rec: RunRecord, row: RosterRow) -> bool:
    return (
        row.path_id is not None
        and row.definition_ref is not None
        and rec.path_id == row.path_id
        and rec.definition_ref == row.definition_ref
    )


def classify_participation(ev: ParticipantEvidence) -> Classification:
    row, profile = ev.row, ev.profile
    # Rule 2. No Runtime evidence is consulted for a row without a path.
    if row.path_id is None:
        return Classification(ParticipationState.UNASSIGNED, 2)

    # Rule 3. A failed progress read is unknown now, whatever was read before (MA-1).
    if ev.progress is None or ev.progress.status == "failed":
        return _unknown(3, "progress_read_failed", ["progress_read"])

    binding = Binding(row.experiment_id, row.participant_id)
    progress = ev.progress
    complete_cap = profile.has(Capability.PROGRESS_COMPLETENESS)
    finished_cap = profile.has(Capability.SESSION_FINISHED)
    plan = ev.plan if profile.has(Capability.PLAN_ACCESS) and ev.plan else None
    finished = progress.session_finished_at is not None and finished_cap

    envelope_ok = progress.status == "ok" and progress.participant_id == row.participant_id
    excluded = False
    rows: list[RunRecord] = []
    if envelope_ok:
        for r in progress.rows:
            if runtime_scope(r, binding) is Scope.EXCLUDED:
                excluded = True
            else:
                rows.append(r)
    subs: list[RunRecord] | None = None
    if ev.submissions is not None:
        subs = []
        for s in ev.submissions:
            if s.kind != "submission":
                continue
            if runtime_scope(s, binding) is Scope.EXCLUDED:
                excluded = True
            else:
                subs.append(s)

    conflicts = _contradictions(ev, progress, rows, subs, plan, finished, complete_cap)
    clean = (
        envelope_ok
        and not excluded
        and not conflicts
        and all(r.state in RECOGNIZED_STATES for r in rows)
        and len({r.activity_id for r in rows}) == len(rows)
    )

    # Rule 4.
    if conflicts:
        return _unknown(4, "conflicting", [], conflicts, skew=ev.per_source)

    # An envelope for another participant proves nothing about this one.
    if progress.status == "ok" and not envelope_ok:
        return _unknown(10, "evidence_insufficient", ["progress_envelope_match"])

    in_progress = [r for r in rows if r.state == "in_progress"]
    states = [r.state for r in rows]

    # Rule 5. Completion needs the finish value, never a count of completed rows.
    if finished and clean and not in_progress and rows and all(s == "completed" for s in states):
        unchecked = plan is None or subs is None
        return Classification(
            ParticipationState.COMPLETED,
            5,
            evidence=("session_finished_at",)
            + (("plan_or_submissions_unchecked",) if unchecked else ()),
        )

    # Rule 6. Only participation-level evidence, never a failed/incomplete/timed-out occurrence.
    if ev.participation_ended and clean:
        return Classification(
            ParticipationState.ENDED_WITHOUT_COMPLETION, 6, evidence=("participation_ended",)
        )

    # Rule 7. "In progress" reports a record, never a currently active participant.
    if in_progress:
        return Classification(ParticipationState.IN_PROGRESS, 7, evidence=("in_progress_row",))

    # Rule 8. Between completed occurrences, under a complete and clean read.
    planned_ok = plan is not None
    if (
        planned_ok
        and complete_cap
        and clean
        and subs is not None
        and rows
        and all(s == "completed" for s in states)
        and not finished
    ):
        started = {r.activity_id for r in rows}
        matched = {s.activity_id for s in subs if full_match(s, row, plan.get(s.activity_id))}
        if any(a not in started and a not in matched for a in plan):
            return Classification(
                ParticipationState.IN_PROGRESS,
                8,
                "between_activities",
                evidence=("completed_rows", "planned_occurrence_without_row"),
            )

    # Rule 9. Needs a completeness guarantee, a clean read and an empty submissions read.
    if complete_cap and clean and not rows and not finished and subs is not None and not subs:
        return Classification(ParticipationState.NOT_STARTED, 9)

    # Rule 10.
    result = _unknown(
        10,
        "evidence_insufficient",
        _missing(ev, rows, subs, plan, clean, complete_cap, finished),
    )
    confirmed = (
        plan is not None
        and subs is not None
        and all(any(full_match(s, row, planned) for s in subs) for planned in plan.values())
    )
    return replace(result, all_planned_confirmed=confirmed)


def _contradictions(
    ev: ParticipantEvidence,
    progress: ProgressRead,
    rows: list[RunRecord],
    subs: list[RunRecord] | None,
    plan: dict[UUID, PlannedOccurrence] | None,
    finished: bool,
    complete_cap: bool,
) -> list[str]:
    row = ev.row
    found: list[str] = []
    if progress.status == "not_found":
        return ["participant_not_found"]
    if any(r.state not in RECOGNIZED_STATES for r in rows):
        found.append("unrecognized_state")
    if len({r.activity_id for r in rows}) != len(rows):
        found.append("duplicate_activity")
    if any(not _consistent(r, row) for r in rows) or any(
        not _consistent(s, row) for s in subs or ()
    ):
        found.append("path_or_reference_differs")
    # With a resolved plan a row must match its planned occurrence in full. A row that does not is
    # an unmatched record and supports no state.
    if plan is not None and any(not full_match(r, row, plan.get(r.activity_id)) for r in rows):
        found.append("progress_differs_from_plan")
    if finished and any(r.state == "in_progress" for r in rows):
        found.append("in_progress_after_session_finished")
    if subs is not None and (
        plan_free_conflicts(rows, subs, progress_complete=complete_cap)
        or configuration_disagreements(rows, subs)
    ):
        found.append("rows_and_submissions_disagree")
    if subs and conflicting_confirmations(subs):
        found.append("conflicting_confirmations")
    if finished and plan is not None:
        completed = {r.activity_id for r in rows if r.state == "completed"}
        matched = (
            None
            if subs is None
            else {s.activity_id for s in subs if full_match(s, row, plan.get(s.activity_id))}
        )
        if any(a not in completed or (matched is not None and a not in matched) for a in plan):
            found.append("session_finished_with_incomplete_plan")
    return found


def _missing(
    ev: ParticipantEvidence,
    rows: list[RunRecord],
    subs: list[RunRecord] | None,
    plan: dict[UUID, PlannedOccurrence] | None,
    clean: bool,
    complete_cap: bool,
    finished: bool,
) -> list[str]:
    missing: list[str] = []
    states = [r.state for r in rows]
    if not clean:
        missing.append("clean_read")
    if rows and all(s == "completed" for s in states) and not finished:
        # N of N without completion evidence is not completion (MC-19).
        missing.append("participation_end_reported_by_runtime")
    if rows and states[-1] in _TERMINAL_NOT_COMPLETED:
        missing.append("participation_level_evidence")
    if not complete_cap:
        missing.append("progress_completeness")
    if subs is None:
        missing.append("submissions_read")
    if rows and plan is None:
        missing.append("plan")
    if not missing:
        missing.append("participation_level_evidence")
    return missing
