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
from app.modules.monitoring.messages import source_unavailable_class, state_class
from app.modules.monitoring.schemas import (
    CountDto,
    CoverageDto,
    ExperiencedConfigDto,
    InputStatus,
    LabelDto,
    MessageDto,
    NamedId,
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


def failure_cause(outcome: NotFound | Failed) -> str:
    return "not_recognized" if isinstance(outcome, NotFound) else outcome.cause


@dataclass
class Reads:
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
        self.record(source, None if isinstance(outcome, Ok) else failure_cause(outcome))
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
                    read_marker=None if reads == failed else marker(snap, source),
                    cause=self.cause.get(source),  # type: ignore[arg-type]
                    failed_reads=failed,
                    reads=reads,
                )
            )
        return result

    def affected(self) -> list[SourceName]:
        return [s for s in SOURCES if self.failed.get(s, 0)]


def marker(snap: ReadSnapshot, source: str) -> datetime:
    return snap.source_markers.get(source, snap.read_marker)


def build_overview(
    snap: ReadSnapshot,
    providers: Providers,
    profile: ContractProfile,
    experiment_id: UUID,
    release_scope: str,
    request_generation: int | None = None,
) -> OverviewOut:
    """L1: the roster with its summary. One snapshot, one provider call per documented read."""
    reads = Reads()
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
        return _envelope(snap, reads, experiment_id, release_scope, request_generation, rows=None)

    plans = _read_plans(snap, providers, profile, experiment_id, items, reads)
    records = _read_submissions(snap, providers, experiment_id, reads)
    progress = _read_progress(snap, providers, items, reads)

    rows = {i.participant_id: roster_row(experiment_id, i) for i in items}
    plan_of = {pid: plans.get(plan_key(r)) for pid, r in rows.items()}
    # `list_submissions` returns the whole experiment: each participant sees only their own.
    by_participant: dict[UUID, list[RunRecord]] = {}
    for record in records or ():
        by_participant.setdefault(record.participant_id, []).append(record)
    progress_records = [rec for read in progress.values() for rec in _in_envelope(read)]
    partition = partition_records(
        [*(records or ()), *progress_records], Binding(experiment_id, None), rows, plan_of
    )
    # Labels come after the partition: the unmatched records name the variants to label.
    labels = _read_labels(snap, providers, items, partition.unmatched, reads)
    # A progress envelope of another participant was dropped before any record was derived.
    foreign_envelope = any(
        read.status == "ok" and pid != read.participant_id for pid, read in progress.items()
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
        subs = None if records is None else tuple(by_participant.get(pid, ()))
        dto, classification = participant_row(
            snap, profile, experiment_id, item, rows[pid], plan_of[pid], plans, labels,
            progress.get(pid), records, subs, pid in failed_ids,
        )  # fmt: skip
        classified.append(classification)
        dtos.append(dto)
    return _envelope(
        snap,
        reads,
        experiment_id,
        release_scope,
        request_generation,
        rows=dtos,
        classified=classified,
        integrity_warning=partition.integrity_warning or foreign_envelope,
        unmatched=[unmatched_dto(r, labels) for r in partition.unmatched],
    )


def participant_row(
    snap: ReadSnapshot,
    profile: ContractProfile,
    experiment_id: UUID,
    item: Any,
    row: RosterRow,
    plan: Plan | None,
    plans: dict[tuple[UUID, UUID], Plan | None],
    labels: Mapping[UUID, Mapping[UUID, str] | None],
    progress: ProgressRead | None,
    records: list[RunRecord] | None,
    subs: tuple[RunRecord, ...] | None,
    technical_failure: bool,
) -> tuple[RosterRowDto, Classification]:
    """One roster row. The overview and the participant detail both come through here, so a
    participant's state, count and input status are decided by one piece of code."""
    pid = item.participant_id
    classification = classify_participation(
        ParticipantEvidence(
            row=row,
            profile=profile,
            progress=progress,
            submissions=subs,
            plan=plan,
            per_source=snap.consistency == "per_source",
        )
    )
    counts = compute_counts(
        Binding(experiment_id, pid), row, plan, None if subs is None else list(subs)
    )
    inputs = input_statuses(snap, row, plans, labels, progress, records)
    indicators = []
    if any(s.status == "unavailable" for s in inputs.values()):
        indicators.append("read_problem")
    if technical_failure:
        indicators.append("technical_failure")
    dto = RosterRowDto(
        participant_id=pid,
        participant_code=item.participant_code,
        path_id=row.path_id,
        path_name=path_label(row, labels),
        state=StateDto(
            value=classification.state,
            reason=classification.reason,
            missing_evidence=list(classification.missing),
            conflicts=list(classification.conflicts),
            possible_read_skew=classification.possible_read_skew,
            message_class=state_class(classification),
        ),
        count=count_dto(row, counts),
        indicators=indicators,  # type: ignore[arg-type]
        inputs=inputs,
    )
    return dto, classification


def _envelope(
    snap: ReadSnapshot,
    reads: Reads,
    experiment_id: UUID,
    release_scope: str,
    request_generation: int | None,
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
        # An excluded or unmatched record makes coverage incomplete without naming a source (12.4).
        partial_sources=bool(affected) or integrity_warning or bool(unmatched),
    )
    counts = None if summary.counts is None else dict(summary.counts)
    return OverviewOut(
        experiment_id=experiment_id,
        release_scope=release_scope,  # type: ignore[arg-type]
        snapshot=snapshot_dto(snap, request_generation),
        sources=reads.statuses(snap),
        rows=rows,
        summary=SummaryDto(counts=counts),
        coverage=CoverageDto(
            complete=summary.coverage_complete,
            affected_sources=affected,
            integrity_warning=integrity_warning,
        ),
        unmatched=unmatched or [],
        messages=[
            *source_messages(reads),
            *(
                MessageDto(message_class="MC-12", participant_id=r.participant_id)
                for r in rows or ()
                if "technical_failure" in r.indicators
            ),
            *integrity_messages(integrity_warning, unmatched),
        ],
    )


def snapshot_dto(snap: ReadSnapshot, request_generation: int | None) -> SnapshotDto:
    return SnapshotDto(
        read_marker=snap.read_marker,
        consistency=snap.consistency,
        note=snap.note,
        request_generation=request_generation,
    )


def source_messages(reads: Reads) -> list[MessageDto]:
    """MC-7 or MC-9 for each source with a failed read, and MC-13 once: a read problem is not a
    recorded technical failure of a participant (10.5)."""
    messages = [
        MessageDto(message_class=source_unavailable_class(s), source=s) for s in reads.affected()
    ]
    return [*messages, MessageDto(message_class="MC-13")] if messages else []


def integrity_messages(
    integrity_warning: bool, unmatched: list[UnmatchedRecordDto] | None
) -> list[MessageDto]:
    messages: list[MessageDto] = []
    if integrity_warning:
        messages.append(MessageDto(message_class="MC-22"))
    if unmatched:
        messages.append(MessageDto(message_class="MC-24"))
    return messages


def _known_empty(
    snap: ReadSnapshot,
    providers: Providers,
    profile: ContractProfile,
    experiment_id: UUID,
    reads: Reads,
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


def roster_row(experiment_id: UUID, item: Any) -> RosterRow:
    return RosterRow(item.participant_id, experiment_id, item.assigned_path_id, item.definition_ref)


def plan_key(row: RosterRow) -> tuple[UUID, UUID] | None:
    if row.path_id is None or row.definition_ref is None:
        return None
    return (row.path_id, row.definition_ref)


def _read_plans(
    snap: ReadSnapshot,
    providers: Providers,
    profile: ContractProfile,
    experiment_id: UUID,
    items: list[Any],
    reads: Reads,
) -> dict[tuple[UUID, UUID], Plan | None]:
    keys = {k for i in items if (k := plan_key(roster_row(experiment_id, i))) is not None}
    plans: dict[tuple[UUID, UUID], Plan | None] = {}
    for key in sorted(keys, key=str):  # once per distinct path and reference
        outcome = reads.watch("plan", gw.get_execution_path(snap, providers, profile, *key))
        plans[key] = plan_of_outcome(outcome, experiment_id, reads)
    return plans


def plan_of_outcome(outcome: ReadOutcome[Any], experiment_id: UUID, reads: Reads) -> Plan | None:
    if isinstance(outcome, Ok) and outcome.value.experiment_id != experiment_id:
        # Another experiment's plan is excluded, never used.
        reads.failed["plan"] = reads.failed.get("plan", 0) + 1
        reads.cause.setdefault("plan", "not_recognized")
        return None
    if not isinstance(outcome, Ok):
        return None
    return {
        a.activity_id: PlannedOccurrence(a.activity_id, a.task_variant_id, a.condition_id)
        for a in outcome.value.activities
    }


def _read_labels(
    snap: ReadSnapshot,
    providers: Providers,
    items: list[Any],
    unmatched: tuple[RunRecord, ...],
    reads: Reads,
) -> dict[UUID, Mapping[UUID, str] | None]:
    """Path names by reference, plus the variant and condition names of unmatched records that
    were recorded under a roster reference. A record under any other reference gets no extra
    call: its names are stated as unavailable. None marks a reference that could not be read."""
    paths_by_ref: dict[UUID, list[UUID]] = {}
    for i in items:
        if i.assigned_path_id is not None and i.definition_ref is not None:
            paths_by_ref.setdefault(i.definition_ref, []).append(i.assigned_path_id)
    labels: dict[UUID, Mapping[UUID, str] | None] = {}
    for ref in sorted(paths_by_ref, key=str):
        request: dict[str, list[UUID]] = {"path_ids": sorted(set(paths_by_ref[ref]), key=str)}
        for key, attr in (("variant_ids", "task_variant_id"), ("condition_ids", "condition_id")):
            ids = {getattr(r, attr) for r in unmatched if r.definition_ref == ref} - {None}
            if ids:
                request[key] = sorted(ids, key=str)
        outcome = reads.watch("labels", gw.get_definition_labels(snap, providers, request, ref))
        labels[ref] = outcome.value.labels if isinstance(outcome, Ok) else None
    return labels


def _read_submissions(
    snap: ReadSnapshot, providers: Providers, experiment_id: UUID, reads: Reads
) -> list[RunRecord] | None:
    outcome = reads.watch("submissions", gw.list_submissions(snap, providers, experiment_id))
    if not isinstance(outcome, Ok):
        return None
    return [submission_record(s) for s in outcome.value]  # `raw_output` is not read here


def submission_record(s: Any) -> RunRecord:
    return RunRecord(
        kind="submission",
        experiment_id=s.experiment_id,
        participant_id=s.participant_id,
        path_id=s.path_id,
        definition_ref=s.definition_ref,
        activity_id=s.activity_id,
        task_variant_id=s.task_variant_id,
        condition_id=s.condition_id,
        submission_id=s.submission_id,
        submitted_at=s.submitted_at,
        duration_ms=s.duration_ms,
    )


def progress_record(participant_id: UUID, a: Any) -> RunRecord:
    return RunRecord(
        kind="progress",
        experiment_id=a.experiment_id,
        participant_id=participant_id,
        path_id=a.path_id,
        definition_ref=a.definition_ref,
        activity_id=a.activity_id,
        task_variant_id=a.task_variant_id,
        condition_id=a.condition_id,
        state=a.state,
        started_at=a.started_at,
        ended_at=a.ended_at,
        duration_ms=a.duration_ms,
    )


def _read_progress(
    snap: ReadSnapshot, providers: Providers, items: list[Any], reads: Reads
) -> dict[UUID, ProgressRead]:
    result: dict[UUID, ProgressRead] = {}
    for item in sorted(items, key=lambda i: str(i.participant_id)):
        if item.assigned_path_id is None:
            continue  # no path: no progress call (MA-2)
        outcome = reads.watch("progress", gw.get_progress(snap, providers, item.participant_id))
        result[item.participant_id] = progress_read(outcome, item.participant_id)
    return result


def progress_read(outcome: ReadOutcome[Any], requested_id: UUID) -> ProgressRead:
    if isinstance(outcome, Ok):
        p = outcome.value
        if p.participant_id != requested_id:
            # The envelope is checked first: nothing of another participant's result is derived.
            return ProgressRead("ok", p.participant_id)
        return ProgressRead(
            "ok",
            p.participant_id,
            # `partial_output` is not read here
            tuple(progress_record(p.participant_id, a) for a in p.activities),
            p.session_finished_at,
        )
    return ProgressRead("not_found" if isinstance(outcome, NotFound) else "failed")


def _in_envelope(read: ProgressRead) -> tuple[RunRecord, ...]:
    # Rows of a failed or foreign read are not evidence of anyone.
    return read.rows if read.status == "ok" else ()


def name_of(
    labels: Mapping[UUID, Mapping[UUID, str] | None], ref: UUID | None, entity_id: UUID
) -> NamedId:
    found = labels.get(ref) if ref is not None else None
    text = None if found is None else found.get(entity_id)
    # An unavailable name is stated, never replaced by another name or the identifier.
    return NamedId(
        id=entity_id,
        name=LabelDto(status="available", text=text) if text else LabelDto(status="unavailable"),
    )


def experienced_config(
    rec: Any, labels: Mapping[UUID, Mapping[UUID, str] | None]
) -> ExperiencedConfigDto:
    """What Runtime recorded for a record. Never replaced by the plan."""
    ref = rec.definition_ref
    return ExperiencedConfigDto(
        experiment_id=rec.experiment_id,
        path_id=rec.path_id,
        definition_ref=ref,
        task_variant=None
        if rec.task_variant_id is None
        else name_of(labels, ref, rec.task_variant_id),
        condition=None if rec.condition_id is None else name_of(labels, ref, rec.condition_id),
    )


def unmatched_dto(
    r: RunRecord, labels: Mapping[UUID, Mapping[UUID, str] | None]
) -> UnmatchedRecordDto:
    """Metadata of an unmatched record: recorded configuration, times and `duration_ms`."""
    return UnmatchedRecordDto(
        kind=r.kind,
        activity_id=r.activity_id,
        submission_id=r.submission_id,
        experienced=experienced_config(r, labels),
        started_at=r.started_at,
        ended_at=r.ended_at,
        submitted_at=r.submitted_at,
        duration_ms=r.duration_ms,
    )


def path_label(row: RosterRow, labels: Mapping[UUID, Mapping[UUID, str] | None]) -> LabelDto:
    if row.path_id is None:
        return LabelDto(status="not_applicable")
    found = labels.get(row.definition_ref) if row.definition_ref is not None else None
    name = None if found is None else found.get(row.path_id)
    # An unavailable name is stated, never replaced by another name or the identifier.
    return LabelDto(status="available", text=name) if name else LabelDto(status="unavailable")


def count_dto(row: RosterRow, counts: Counts) -> CountDto:
    if row.path_id is None:
        return CountDto(kind="dash")
    if counts.show_fraction and counts.confirmed is not None and counts.planned is not None:
        return CountDto(kind="fraction", confirmed=counts.confirmed, planned=counts.planned)
    if counts.submitted_without_plan is not None:
        return CountDto(kind="submitted_without_plan", submitted=counts.submitted_without_plan)
    return CountDto(kind="unknown", planned=counts.planned)


def input_statuses(
    snap: ReadSnapshot,
    row: RosterRow,
    plans: dict[tuple[UUID, UUID], Plan | None],
    labels: Mapping[UUID, Mapping[UUID, str] | None],
    progress: ProgressRead | None,
    records: list[RunRecord] | None,
) -> dict[SourceName, InputStatus]:
    def current(source: str) -> InputStatus:
        return InputStatus(status="current", read_marker=marker(snap, source))

    unavailable = InputStatus(status="unavailable")
    not_applicable = InputStatus(status="not_applicable")
    inputs: dict[SourceName, InputStatus] = {"roster": current("roster")}
    if row.path_id is None:  # an unassigned participant uses no other input
        for source in ("plan", "progress", "submissions", "labels"):
            inputs[source] = not_applicable  # type: ignore[index]
        return inputs
    key = plan_key(row)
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
