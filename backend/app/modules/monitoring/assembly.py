"""Use cases of the Monitoring read endpoints (Spec 05 design, "Three logical loads").
Orchestration only: provider reads go through `gateways`, every rule comes from the pure modules.
Raw output is turned into an output-free `RunRecord` the moment it is read, so no response can
carry it. A failed read is carried as its own outcome and is never presented as empty or zero.
"""

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, get_args
from uuid import UUID

from app.modules.monitoring import gateways as gw
from app.modules.monitoring.assumptions import Capability, ContractProfile
from app.modules.monitoring.classification import (
    Classification,
    ParticipantEvidence,
    ProgressRead,
    classify_participation,
)
from app.modules.monitoring.errors import ExperimentNotFoundForMonitoring
from app.modules.monitoring.evidence import (
    Binding,
    Counts,
    PlannedOccurrence,
    RosterRow,
    RunRecord,
    compute_counts,
    partition_records,
)
from app.modules.monitoring.gateways import Failed, NotFound, Ok, Providers, ReadOutcome
from app.modules.monitoring.schemas import (
    CountDto,
    CoverageDto,
    InputStatus,
    LabelDto,
    OverviewOut,
    RosterRowDto,
    SnapshotDto,
    SourceName,
    SourceStatus,
    StateDto,
    SummaryDto,
    UnmatchedRecordDto,
)
from app.modules.monitoring.snapshot import ReadSnapshot
from app.modules.monitoring.summary import summarize

SOURCES: tuple[SourceName, ...] = get_args(SourceName)
Plan = dict[UUID, PlannedOccurrence]


def _cause(outcome: NotFound | Failed) -> str:
    return "not_recognized" if isinstance(outcome, NotFound) else outcome.cause


@dataclass
class _Reads:
    """Counts the reads of each source and keeps the first failure cause."""

    reads: dict[str, int] = field(default_factory=dict)
    failed: dict[str, int] = field(default_factory=dict)
    cause: dict[str, str] = field(default_factory=dict)

    def record(self, source: str, cause: str | None = None) -> None:
        self.reads[source] = self.reads.get(source, 0) + 1
        if cause is not None:
            self.failed[source] = self.failed.get(source, 0) + 1
            self.cause.setdefault(source, cause)

    def watch(self, source: str, outcome: ReadOutcome[Any]) -> ReadOutcome[Any]:
        self.record(source, None if isinstance(outcome, Ok) else _cause(outcome))
        return outcome

    def statuses(self, snap: ReadSnapshot) -> list[SourceStatus]:
        result = []
        for source in SOURCES:
            reads, failed = self.reads.get(source, 0), self.failed.get(source, 0)
            status = "not_applicable" if reads == 0 else "unavailable" if failed else "current"
            result.append(
                SourceStatus(
                    source=source,
                    status=status,
                    read_marker=None if reads == failed else _marker(snap, source),
                    cause=self.cause.get(source),  # type: ignore[arg-type]
                    failed_reads=failed,
                    reads=reads,
                )
            )
        return result

    def affected(self) -> list[SourceName]:
        return [s for s in SOURCES if self.failed.get(s, 0)]


def _marker(snap: ReadSnapshot, source: str) -> datetime:
    return snap.source_markers.get(source, snap.read_marker)


def build_overview(
    snap: ReadSnapshot,
    providers: Providers,
    profile: ContractProfile,
    experiment_id: UUID,
    release_scope: str,
) -> OverviewOut:
    """L1: the roster with its summary. One snapshot, one provider call per documented read."""
    reads = _Reads()
    roster = reads.watch("roster", gw.list_participants(snap, providers, experiment_id))
    if isinstance(roster, NotFound):
        raise ExperimentNotFoundForMonitoring
    items = [] if isinstance(roster, Failed) else list(roster.value)
    if isinstance(roster, Failed) or (
        not items and not _known_empty(snap, providers, profile, experiment_id, reads)
    ):
        if isinstance(roster, Ok):  # an empty roster that cannot be verified is not "empty"
            reads.failed["roster"] = reads.failed.get("roster", 0) + 1
            reads.cause.setdefault("roster", "not_recognized")
        return _envelope(snap, reads, experiment_id, release_scope, rows=None)

    plans = _read_plans(snap, providers, profile, experiment_id, items, reads)
    labels = _read_labels(snap, providers, items, reads)
    records = _read_submissions(snap, providers, experiment_id, reads)
    progress = _read_progress(snap, providers, items, reads)

    rows = {i.participant_id: _roster_row(experiment_id, i) for i in items}
    plan_of = {pid: plans.get(_plan_key(r)) for pid, r in rows.items()}
    # `list_submissions` returns the whole experiment: each participant sees only their own.
    by_participant: dict[UUID, list[RunRecord]] = {}
    for record in records or ():
        by_participant.setdefault(record.participant_id, []).append(record)
    progress_records = [rec for read in progress.values() for rec in _in_envelope(read)]
    partition = partition_records(
        [*(records or ()), *progress_records], Binding(experiment_id, None), rows, plan_of
    )
    failed_ids = {
        r.participant_id
        for r in (*partition.matched, *partition.occurrence_evidence)
        if r.kind == "progress" and r.state == "failed"
    }

    dtos: list[RosterRowDto] = []
    classified: list[Classification] = []
    for item in sorted(items, key=lambda i: (i.participant_code, str(i.participant_id))):
        pid = item.participant_id
        row = rows[pid]
        subs = None if records is None else tuple(by_participant.get(pid, ()))
        plan = plan_of[pid]
        classification = classify_participation(
            ParticipantEvidence(
                row=row,
                profile=profile,
                progress=progress.get(pid),
                submissions=subs,
                plan=plan,
                per_source=snap.consistency == "per_source",
            )
        )
        counts = compute_counts(
            Binding(experiment_id, pid), row, plan, None if subs is None else list(subs)
        )
        inputs = _inputs(snap, row, plans, labels, progress.get(pid), records)
        indicators = []
        if any(s.status == "unavailable" for s in inputs.values()):
            indicators.append("read_problem")
        if pid in failed_ids:
            indicators.append("technical_failure")
        classified.append(classification)
        dtos.append(
            RosterRowDto(
                participant_id=pid,
                participant_code=item.participant_code,
                path_id=row.path_id,
                path_name=_path_label(row, labels),
                state=StateDto(
                    value=classification.state,
                    reason=classification.reason,
                    missing_evidence=list(classification.missing),
                    conflicts=list(classification.conflicts),
                    possible_read_skew=classification.possible_read_skew,
                ),
                count=_count(row, counts),
                indicators=indicators,  # type: ignore[arg-type]
                inputs=inputs,
            )
        )
    return _envelope(
        snap,
        reads,
        experiment_id,
        release_scope,
        rows=dtos,
        classified=classified,
        integrity_warning=partition.integrity_warning,
        unmatched=[
            UnmatchedRecordDto(
                kind=r.kind, activity_id=r.activity_id, submission_id=r.submission_id
            )
            for r in partition.unmatched
        ],
    )


def _envelope(
    snap: ReadSnapshot,
    reads: _Reads,
    experiment_id: UUID,
    release_scope: str,
    *,
    rows: list[RosterRowDto] | None,
    classified: list[Classification] | None = None,
    integrity_warning: bool = False,
    unmatched: list[UnmatchedRecordDto] | None = None,
) -> OverviewOut:
    affected = reads.affected()
    summary = summarize(
        classified if rows is not None else None,
        roster_known_empty=rows is not None and not rows,
        partial_sources=bool(affected),
    )
    counts = None if summary.counts is None else dict(summary.counts)
    return OverviewOut(
        experiment_id=experiment_id,
        release_scope=release_scope,  # type: ignore[arg-type]
        snapshot=SnapshotDto(
            read_marker=snap.read_marker, consistency=snap.consistency, note=snap.note
        ),
        sources=reads.statuses(snap),
        rows=rows,
        summary=SummaryDto(counts=counts),
        coverage=CoverageDto(
            complete=summary.coverage_complete,
            affected_sources=affected,
            integrity_warning=integrity_warning,
        ),
        unmatched=unmatched or [],
    )


def _known_empty(
    snap: ReadSnapshot,
    providers: Providers,
    profile: ContractProfile,
    experiment_id: UUID,
    reads: _Reads,
) -> bool:
    """An empty list proves an empty experiment only with the roster extension (the provider
    raises for an unknown experiment) or when the experiment can be found by its label."""
    if profile.has(Capability.ROSTER_EXTENSION):
        return True
    outcome = reads.watch(
        "labels",
        gw.get_definition_labels(snap, providers, {"experiment_ids": [experiment_id]}, None),
    )
    return isinstance(outcome, Ok) and experiment_id in outcome.value.labels


def _roster_row(experiment_id: UUID, item: Any) -> RosterRow:
    return RosterRow(item.participant_id, experiment_id, item.assigned_path_id, item.definition_ref)


def _plan_key(row: RosterRow) -> tuple[UUID, UUID] | None:
    if row.path_id is None or row.definition_ref is None:
        return None
    return (row.path_id, row.definition_ref)


def _read_plans(
    snap: ReadSnapshot,
    providers: Providers,
    profile: ContractProfile,
    experiment_id: UUID,
    items: list[Any],
    reads: _Reads,
) -> dict[tuple[UUID, UUID], Plan | None]:
    keys = {k for i in items if (k := _plan_key(_roster_row(experiment_id, i))) is not None}
    plans: dict[tuple[UUID, UUID], Plan | None] = {}
    for key in sorted(keys, key=str):  # once per distinct path and reference
        outcome = reads.watch("plan", gw.get_execution_path(snap, providers, profile, *key))
        if isinstance(outcome, Ok) and outcome.value.experiment_id != experiment_id:
            # Another experiment's plan is excluded, never used.
            reads.failed["plan"] = reads.failed.get("plan", 0) + 1
            reads.cause.setdefault("plan", "not_recognized")
            plans[key] = None
        elif isinstance(outcome, Ok):
            plans[key] = {
                a.activity_id: PlannedOccurrence(a.activity_id, a.task_variant_id, a.condition_id)
                for a in outcome.value.activities
            }
        else:
            plans[key] = None
    return plans


def _read_labels(
    snap: ReadSnapshot, providers: Providers, items: list[Any], reads: _Reads
) -> dict[UUID, Mapping[UUID, str] | None]:
    """Path names by reference. None marks a reference whose labels could not be read."""
    paths_by_ref: dict[UUID, list[UUID]] = {}
    for i in items:
        if i.assigned_path_id is not None and i.definition_ref is not None:
            paths_by_ref.setdefault(i.definition_ref, []).append(i.assigned_path_id)
    labels: dict[UUID, Mapping[UUID, str] | None] = {}
    for ref in sorted(paths_by_ref, key=str):
        request = {"path_ids": sorted(set(paths_by_ref[ref]), key=str)}
        outcome = reads.watch("labels", gw.get_definition_labels(snap, providers, request, ref))
        labels[ref] = outcome.value.labels if isinstance(outcome, Ok) else None
    return labels


def _read_submissions(
    snap: ReadSnapshot, providers: Providers, experiment_id: UUID, reads: _Reads
) -> list[RunRecord] | None:
    outcome = reads.watch("submissions", gw.list_submissions(snap, providers, experiment_id))
    if not isinstance(outcome, Ok):
        return None
    return [
        RunRecord(
            kind="submission",
            experiment_id=s.experiment_id,
            participant_id=s.participant_id,
            path_id=s.path_id,
            definition_ref=s.definition_ref,
            activity_id=s.activity_id,
            task_variant_id=s.task_variant_id,
            condition_id=s.condition_id,
            submission_id=s.submission_id,
        )  # `raw_output` is deliberately not read
        for s in outcome.value
    ]


def _read_progress(
    snap: ReadSnapshot, providers: Providers, items: list[Any], reads: _Reads
) -> dict[UUID, ProgressRead]:
    result: dict[UUID, ProgressRead] = {}
    for item in sorted(items, key=lambda i: str(i.participant_id)):
        if item.assigned_path_id is None:
            continue  # no path: no progress call (MA-2)
        outcome = reads.watch("progress", gw.get_progress(snap, providers, item.participant_id))
        if isinstance(outcome, Ok):
            p = outcome.value
            result[item.participant_id] = ProgressRead(
                "ok",
                p.participant_id,
                tuple(
                    RunRecord(
                        kind="progress",
                        experiment_id=a.experiment_id,
                        participant_id=p.participant_id,
                        path_id=a.path_id,
                        definition_ref=a.definition_ref,
                        activity_id=a.activity_id,
                        task_variant_id=a.task_variant_id,
                        condition_id=a.condition_id,
                        state=a.state,
                    )  # `partial_output` is deliberately not read
                    for a in p.activities
                ),
                p.session_finished_at,
            )
        else:
            result[item.participant_id] = ProgressRead(
                "not_found" if isinstance(outcome, NotFound) else "failed"
            )
    return result


def _in_envelope(read: ProgressRead) -> tuple[RunRecord, ...]:
    # Rows of a failed or foreign read are not evidence of anyone.
    return read.rows if read.status == "ok" else ()


def _path_label(row: RosterRow, labels: Mapping[UUID, Mapping[UUID, str] | None]) -> LabelDto:
    if row.path_id is None:
        return LabelDto(status="not_applicable")
    found = labels.get(row.definition_ref) if row.definition_ref is not None else None
    name = None if found is None else found.get(row.path_id)
    # An unavailable name is stated, never replaced by another name or the identifier.
    return LabelDto(status="available", text=name) if name else LabelDto(status="unavailable")


def _count(row: RosterRow, counts: Counts) -> CountDto:
    if row.path_id is None:
        return CountDto(kind="dash")
    if counts.show_fraction and counts.confirmed is not None and counts.planned is not None:
        return CountDto(kind="fraction", confirmed=counts.confirmed, planned=counts.planned)
    if counts.submitted_without_plan is not None:
        return CountDto(kind="submitted_without_plan", submitted=counts.submitted_without_plan)
    return CountDto(kind="unknown", planned=counts.planned)


def _inputs(
    snap: ReadSnapshot,
    row: RosterRow,
    plans: dict[tuple[UUID, UUID], Plan | None],
    labels: Mapping[UUID, Mapping[UUID, str] | None],
    progress: ProgressRead | None,
    records: list[RunRecord] | None,
) -> dict[SourceName, InputStatus]:
    def current(source: str) -> InputStatus:
        return InputStatus(status="current", read_marker=_marker(snap, source))

    unavailable = InputStatus(status="unavailable")
    not_applicable = InputStatus(status="not_applicable")
    inputs: dict[SourceName, InputStatus] = {"roster": current("roster")}
    if row.path_id is None:  # an unassigned participant uses no other input
        for source in ("plan", "progress", "submissions", "labels"):
            inputs[source] = not_applicable  # type: ignore[index]
        return inputs
    key = _plan_key(row)
    inputs["plan"] = current("plan") if key and plans.get(key) is not None else unavailable
    inputs["progress"] = (
        unavailable if progress is None or progress.status == "failed" else current("progress")
    )
    inputs["submissions"] = unavailable if records is None else current("submissions")
    inputs["labels"] = (
        current("labels")
        if row.definition_ref is not None and labels.get(row.definition_ref) is not None
        else unavailable
    )
    return inputs
