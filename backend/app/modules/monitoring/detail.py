"""Participant detail use case, the L2 load (Spec 05 design, "Sequence of one detail open").
One snapshot: membership in the roster, the plan, labels, progress and the participant's
submissions. Rules come from `evidence`, `classification` and `occurrence`. This module only
orders the reads and shapes the response. The load changes no record.
"""

from collections.abc import Mapping
from dataclasses import dataclass, replace
from typing import Any
from uuid import UUID

from app.modules.monitoring import gateways as gw
from app.modules.monitoring.assembly import (
    Plan,
    Reads,
    integrity_messages,
    marker,
    participant_row,
    plan_key,
    plan_of_outcome,
    progress_read,
    progress_record,
    roster_row,
    snapshot_dto,
    source_messages,
    submission_record,
)
from app.modules.monitoring.assumptions import Capability, ContractProfile
from app.modules.monitoring.errors import (
    ExperimentNotFoundForMonitoring,
    ParticipantNotInExperiment,
)
from app.modules.monitoring.evidence import (
    Binding,
    PlannedOccurrence,
    RosterRow,
    RunRecord,
    RunRecordClass,
    Scope,
    classify_runtime_record,
    conflicting_confirmations,
    runtime_scope,
)
from app.modules.monitoring.gateways import Failed, NotFound, Ok, Providers
from app.modules.monitoring.messages import MessageClass
from app.modules.monitoring.occurrence import (
    MeasurementIndicator,
    OccurrenceEvidence,
    PermissionView,
    PlanEntry,
    ProgressRowView,
    SubmissionView,
    TimingView,
    build_permission,
    build_timing,
    classify_occurrence,
)
from app.modules.monitoring.schemas import (
    CoverageDto,
    ExperiencedConfigDto,
    InputStatus,
    LabelDto,
    MessageDto,
    NamedId,
    OccurrenceDto,
    OutputPresence,
    PartialOutputDto,
    ParticipantDetailOut,
    PermissionDto,
    PlanDto,
    PlannedConfigDto,
    RecordedSubmissionDto,
    SourceName,
    SubmissionOutDto,
    TimedValueDto,
    TimingDto,
    UnmatchedRecordDto,
)
from app.modules.monitoring.snapshot import ReadSnapshot

Labels = dict[UUID, Mapping[UUID, str] | None]


@dataclass(frozen=True)
class _Classified:
    """A provider record with its decision-table outcome."""

    record: RunRecord
    source: Any
    outcome: RunRecordClass


def build_detail(
    snap: ReadSnapshot,
    providers: Providers,
    profile: ContractProfile,
    experiment_id: UUID,
    participant_id: UUID,
    release_scope: str,
    request_generation: int | None = None,
) -> ParticipantDetailOut:
    reads = Reads()
    roster = reads.watch("roster", gw.list_participants(snap, providers, experiment_id))
    if isinstance(roster, NotFound):
        raise ExperimentNotFoundForMonitoring
    if isinstance(roster, Failed):  # membership cannot be established: nothing else is read
        return _response(
            snap, reads, experiment_id, participant_id, release_scope, request_generation,
            plan=PlanDto(status="not_applicable"), messages=[],
        )  # fmt: skip
    # Membership comes from the roster of this snapshot, never from the URL or the browser.
    item = next((i for i in roster.value if i.participant_id == participant_id), None)
    if item is None:
        raise ParticipantNotInExperiment
    row = roster_row(experiment_id, item)
    if row.path_id is None:  # no assignment: no Runtime evidence is consulted
        header, _ = participant_row(
            snap, profile, experiment_id, item, row, None, {}, {}, None, None, None, False
        )
        return _response(
            snap, reads, experiment_id, participant_id, release_scope, request_generation,
            participant=header, plan=PlanDto(status="not_applicable"), occurrences=[], messages=[],
        )  # fmt: skip

    progress_outcome = reads.watch("progress", gw.get_progress(snap, providers, participant_id))
    submissions_outcome = reads.watch(
        "submissions", gw.list_submissions(snap, providers, experiment_id, participant_id)
    )
    progress = progress_read(progress_outcome)
    progress_acts = (
        list(progress_outcome.value.activities) if isinstance(progress_outcome, Ok) else []
    )
    submissions = list(submissions_outcome.value) if isinstance(submissions_outcome, Ok) else None
    sub_records = None if submissions is None else [submission_record(s) for s in submissions]

    ref, ref_source, ref_cause = _reference(
        row, experiment_id, participant_id, progress_acts, submissions
    )
    plan_activities, plan_dto = _read_plan(
        snap, providers, profile, experiment_id, row, ref, ref_source, ref_cause, reads
    )
    plan: Plan | None = {a.activity_id: _planned(a) for a in plan_activities} or None
    labels = _read_labels(
        snap, providers, row, ref, plan_activities, progress_acts, submissions, reads
    )

    # Matching uses the reference the plan was resolved under, including one taken from Runtime.
    match_row = row if row.definition_ref is not None else replace(row, definition_ref=ref)
    binding = Binding(experiment_id, participant_id)
    classified = [
        _Classified(rec, a, classify_runtime_record(rec, binding, match_row, plan))
        for a in progress_acts
        for rec in (progress_record(participant_id, a),)
    ] + [
        _Classified(rec, s, classify_runtime_record(rec, binding, match_row, plan))
        for s in submissions or ()
        for rec in (submission_record(s),)
    ]
    integrity = any(c.outcome is RunRecordClass.EXCLUDED for c in classified)
    # Computed from every in-scope confirmation, before the plan match: a second confirmation
    # that fails the match is in no occurrence, yet it still breaks Runtime's one-per-activity rule.
    conflicting = conflicting_confirmations(
        r for r in sub_records or () if runtime_scope(r, binding) is Scope.IN_SCOPE
    )

    envelope_ok = progress.status == "ok" and progress.participant_id == participant_id
    progress_rows = [c for c in classified if c.record.kind == "progress"]
    clean = (
        envelope_ok
        and all(
            c.outcome in (RunRecordClass.MATCHED, RunRecordClass.OCCURRENCE_EVIDENCE)
            for c in progress_rows
        )
        and len({c.record.activity_id for c in progress_rows}) == len(progress_rows)
    )
    complete = clean and profile.has(Capability.PROGRESS_COMPLETENESS)

    in_plan = (RunRecordClass.MATCHED,) if plan else (RunRecordClass.OCCURRENCE_EVIDENCE,)
    rows_by_activity: dict[UUID, list[_Classified]] = {}
    for c in progress_rows:
        if c.outcome in in_plan:
            rows_by_activity.setdefault(c.record.activity_id, []).append(c)
    subs_by_activity: dict[UUID, list[_Classified]] = {}
    for c in classified:
        if c.record.kind == "submission" and c.outcome in (
            RunRecordClass.MATCHED,
            RunRecordClass.VERIFIED_SUBMITTED_OCCURRENCE,
        ):
            subs_by_activity.setdefault(c.record.activity_id, []).append(c)

    ctx = _Context(
        snap, reads, labels, plan_dto, release_scope, envelope_ok and clean,
        complete, envelope_ok, submissions is not None, conflicting,
        {a.activity_id: a for a in plan_activities}, ref,
    )  # fmt: skip
    if plan:
        order = [(a.activity_id, a.position) for a in plan_activities]
    else:
        order = sorted(
            {
                (c.record.activity_id, c.source.position)
                for cs in rows_by_activity.values()
                for c in cs
            },
            key=lambda pair: (pair[1], str(pair[0])),
        )
    occurrences = [
        _occurrence(
            ctx, aid, position, rows_by_activity.get(aid, []), subs_by_activity.get(aid, [])
        )
        for aid, position in order
    ]

    header, _ = participant_row(
        snap, profile, experiment_id, item, row,
        plan if ref_source == "assignment" else None,
        {pk: (plan if ref_source == "assignment" else None)} if (pk := plan_key(row)) else {},
        {row.definition_ref: labels.get(row.definition_ref)} if row.definition_ref else {},
        progress, sub_records, None if sub_records is None else tuple(sub_records),
        any(o.technical_failure for o in occurrences),
    )  # fmt: skip

    mismatched = [
        _recorded(c, labels)
        for c in classified
        if c.outcome is RunRecordClass.MISMATCHED_SUBMISSION
    ]
    without_plan = [
        _recorded(c, labels)
        for c in classified
        if c.outcome is RunRecordClass.VERIFIED_SUBMITTED_OCCURRENCE
    ]
    unmatched = [
        UnmatchedRecordDto(
            kind=c.record.kind,
            activity_id=c.record.activity_id,
            submission_id=c.record.submission_id,
        )
        for c in classified
        if c.outcome is RunRecordClass.UNMATCHED
    ]
    messages = [
        *_occurrence_messages(occurrences, release_scope),
        *([MessageDto(message_class="MC-23")] if mismatched else []),
        *integrity_messages(integrity, unmatched),
    ]
    return _response(
        snap, reads, experiment_id, participant_id, release_scope, request_generation,
        participant=header, plan=plan_dto, occurrences=occurrences,
        mismatched=mismatched, without_plan=without_plan, unmatched=unmatched,
        integrity=integrity, messages=messages,
    )  # fmt: skip


def _planned(a: Any) -> PlannedOccurrence:
    return PlannedOccurrence(a.activity_id, a.task_variant_id, a.condition_id)


def _reference(
    row: RosterRow,
    experiment_id: UUID,
    participant_id: UUID,
    progress_acts: list[Any],
    submissions: list[Any] | None,
) -> tuple[UUID | None, str | None, str | None]:
    """The definition reference: the assignment's, otherwise the one Runtime recorded for this
    participant's path. More than one recorded reference is ambiguous and is never guessed."""
    if row.definition_ref is not None:
        return row.definition_ref, "assignment", None
    found = {
        r.definition_ref
        for r in (*progress_acts, *(submissions or ()))
        if r.definition_ref is not None
        and r.path_id == row.path_id
        and r.experiment_id == experiment_id
        and getattr(r, "participant_id", participant_id) == participant_id
    }
    if len(found) == 1:
        return next(iter(found)), "runtime_records", None
    return None, None, "ambiguous_reference" if found else "no_reference"


def _read_plan(
    snap: ReadSnapshot,
    providers: Providers,
    profile: ContractProfile,
    experiment_id: UUID,
    row: RosterRow,
    ref: UUID | None,
    ref_source: str | None,
    ref_cause: str | None,
    reads: Reads,
) -> tuple[list[Any], PlanDto]:
    if ref is None:
        reads.record("plan", ref_cause)
        return [], PlanDto(status="unavailable", cause=ref_cause)  # type: ignore[arg-type]
    outcome = reads.watch("plan", gw.get_execution_path(snap, providers, profile, row.path_id, ref))
    plan = plan_of_outcome(outcome, experiment_id, reads)
    if isinstance(outcome, Ok) and plan is not None:
        activities = sorted(outcome.value.activities, key=lambda a: a.position)
        return activities, PlanDto(
            status="resolved",
            reference_source=ref_source,
            definition_ref=ref,  # type: ignore[arg-type]
        )
    if isinstance(outcome, Ok) or isinstance(outcome, NotFound):
        cause = "not_recognized"
    elif outcome.cause == "not_supported":
        cause = "not_authorized"
    else:
        cause = "provider_error"
    return [], PlanDto(
        status="unavailable",
        cause=cause,
        reference_source=ref_source,
        definition_ref=ref,  # type: ignore[arg-type]
    )


def _read_labels(
    snap: ReadSnapshot,
    providers: Providers,
    row: RosterRow,
    plan_ref: UUID | None,
    plan_activities: list[Any],
    progress_acts: list[Any],
    submissions: list[Any] | None,
    reads: Reads,
) -> Labels:
    """One request per distinct reference: the stored one (path, planned names) and, only when
    Runtime recorded another, that one for the experienced names."""
    wanted: dict[UUID, dict[str, set[UUID]]] = {}

    def want(ref: UUID | None, key: str, value: UUID | None) -> None:
        if ref is not None and value is not None:
            wanted.setdefault(ref, {}).setdefault(key, set()).update((value,))

    want(row.definition_ref, "path_ids", row.path_id)
    for a in plan_activities:
        want(plan_ref, "task_ids", a.task_id)
        want(plan_ref, "variant_ids", a.task_variant_id)
        want(plan_ref, "condition_ids", a.condition_id)
    for r in (*progress_acts, *(submissions or ())):
        want(r.definition_ref, "variant_ids", r.task_variant_id)
        want(r.definition_ref, "condition_ids", r.condition_id)
    labels: Labels = {}
    for ref in sorted(wanted, key=str):
        request = {k: sorted(v, key=str) for k, v in wanted[ref].items()}
        outcome = reads.watch("labels", gw.get_definition_labels(snap, providers, request, ref))
        labels[ref] = outcome.value.labels if isinstance(outcome, Ok) else None
    return labels


def _name(labels: Labels, ref: UUID | None, entity_id: UUID) -> NamedId:
    found = labels.get(ref) if ref is not None else None
    text = None if found is None else found.get(entity_id)
    # An unavailable name is stated, never replaced by another name or the identifier.
    return NamedId(
        id=entity_id,
        name=LabelDto(status="available", text=text) if text else LabelDto(status="unavailable"),
    )


@dataclass(frozen=True)
class _Context:
    snap: ReadSnapshot
    reads: Reads
    labels: Labels
    plan: PlanDto
    release_scope: str
    clean_progress: bool
    progress_complete: bool
    progress_ok: bool
    submissions_ok: bool
    conflicting: frozenset[UUID]
    plan_activities: dict[UUID, Any]
    plan_ref: UUID | None


def _experienced(rec: Any, labels: Labels) -> ExperiencedConfigDto:
    ref = rec.definition_ref
    return ExperiencedConfigDto(
        experiment_id=rec.experiment_id,
        path_id=rec.path_id,
        definition_ref=ref,
        task_variant=None
        if rec.task_variant_id is None
        else _name(labels, ref, rec.task_variant_id),
        condition=None if rec.condition_id is None else _name(labels, ref, rec.condition_id),
    )


def _submission_out(s: Any, repeated: bool) -> SubmissionOutDto:
    return SubmissionOutDto(
        submission_id=s.submission_id,
        submitted_at=s.submitted_at,
        duration_ms=s.duration_ms,
        raw_output=s.raw_output,  # as stored: no trimming, normalization or summary
        repeated=repeated,
    )


def _recorded(c: _Classified, labels: Labels) -> RecordedSubmissionDto:
    return RecordedSubmissionDto(
        activity_id=c.source.activity_id,
        submission=_submission_out(c.source, False),
        experienced=_experienced(c.source, labels),
    )


def _occurrence(
    ctx: _Context,
    activity_id: UUID,
    position: int | None,
    rows: list[_Classified],
    subs: list[_Classified],
) -> OccurrenceDto:
    row_views = tuple(
        ProgressRowView(
            activity_id=c.source.activity_id,
            state=c.source.state,
            condition_id=c.source.condition_id,
            started_at=c.source.started_at,
            ended_at=c.source.ended_at,
            duration_ms=c.source.duration_ms,
            measurement=MeasurementIndicator(
                c.source.measurement.status, c.source.measurement.cause
            ),
        )
        for c in rows
    )
    sub_views = tuple(
        SubmissionView(
            c.source.submission_id,
            c.source.condition_id,
            c.source.submitted_at,
            c.source.duration_ms,
        )
        for c in subs
    )
    evidence = OccurrenceEvidence(
        activity_id=activity_id,
        rows=row_views,
        submissions=sub_views,
        progress_ok=ctx.progress_ok,
        progress_complete=ctx.progress_complete,
        submissions_ok=ctx.submissions_ok,
        confirmations_conflict=activity_id in ctx.conflicting,
    )
    result = classify_occurrence(evidence)
    timing = build_timing(evidence, result.status)
    planned_act = ctx.plan_activities.get(activity_id)
    experienced_src = rows[0].source if rows else subs[0].source if subs else None
    ids = [c.source.submission_id for c in subs]
    permission = build_permission(
        None
        if planned_act is None
        else PlanEntry(planned_act.condition_id, planned_act.ai_access_allowed),
        None if experienced_src is None else experienced_src.condition_id,
    )
    partial = rows[0].source.partial_output if rows else None
    inputs = _inputs(ctx)
    return OccurrenceDto(
        activity_id=activity_id,
        position=position,
        planned=None
        if planned_act is None
        else PlannedConfigDto(
            task=_name(ctx.labels, ctx.plan_ref, planned_act.task_id),
            task_variant=_name(ctx.labels, ctx.plan_ref, planned_act.task_variant_id),
            condition=_name(ctx.labels, ctx.plan_ref, planned_act.condition_id),
            ai_access_allowed=planned_act.ai_access_allowed,
        ),
        experienced=None if experienced_src is None else _experienced(experienced_src, ctx.labels),
        status=result.status.value,  # type: ignore[arg-type]
        timing=_timing(timing),
        submissions=[
            _submission_out(c.source, ids.count(c.source.submission_id) > 1) for c in subs
        ],
        submissions_state=_presence(ctx.submissions_ok, bool(subs)),
        partial_output=None if partial is None else PartialOutputDto(text=partial),
        partial_output_state=_presence(ctx.progress_ok, partial is not None),
        technical_failure=result.technical_failure,
        permission=_permission(permission, ctx.release_scope),
        inputs=inputs,
    )


def _presence(read_ok: bool, present: bool) -> OutputPresence:
    # An absent output (read succeeded, nothing recorded) differs from an unavailable one (8.5).
    if not read_ok:
        return "unavailable"
    return "present" if present else "none_recorded"


def _permission(view: PermissionView, release_scope: str) -> PermissionDto:
    return PermissionDto(
        status=view.status,
        experienced_condition_established=view.experienced_condition_established,
        chat_available=release_scope == "full",
    )


def _timing(view: TimingView) -> TimingDto:
    return TimingDto(
        marker=view.marker,
        cause=view.cause,
        values=[
            TimedValueDto(
                field=v.field, value=v.value, source=v.source, unit=v.unit, invalid=v.invalid
            )
            for v in view.values
        ],
        durations_differ=view.durations_differ,
        time_zone=view.time_zone,
    )


def _inputs(ctx: _Context) -> dict[SourceName, InputStatus]:
    def state(source: SourceName, ok: bool) -> InputStatus:
        if not ok:
            return InputStatus(status="unavailable")
        return InputStatus(status="current", read_marker=marker(ctx.snap, source))

    return {
        "roster": state("roster", True),
        "plan": state("plan", ctx.plan.status == "resolved"),
        "progress": state("progress", ctx.progress_ok),
        "submissions": state("submissions", ctx.submissions_ok),
        "labels": state("labels", not ctx.reads.failed.get("labels", 0)),
    }


def _occurrence_messages(occurrences: list[OccurrenceDto], release_scope: str) -> list[MessageDto]:
    messages: list[MessageDto] = []

    def add(message_class: MessageClass, o: OccurrenceDto) -> None:
        messages.append(MessageDto(message_class=message_class, activity_id=o.activity_id))

    for o in occurrences:
        add("MC-11", o)  # every output area carries the not-visible-content note
        if release_scope == "minimum":
            add("MC-5", o)
        if o.technical_failure:
            add("MC-12", o)
        if o.partial_output is not None:
            add("MC-10", o)
        if any(v.invalid for v in o.timing.values):
            add("MC-18", o)
    return messages


def _response(
    snap: ReadSnapshot,
    reads: Reads,
    experiment_id: UUID,
    participant_id: UUID,
    release_scope: str,
    request_generation: int | None,
    *,
    plan: PlanDto,
    messages: list[MessageDto],
    participant: Any = None,
    occurrences: list[OccurrenceDto] | None = None,
    mismatched: list[RecordedSubmissionDto] | None = None,
    without_plan: list[RecordedSubmissionDto] | None = None,
    unmatched: list[UnmatchedRecordDto] | None = None,
    integrity: bool = False,
) -> ParticipantDetailOut:
    affected = reads.affected()
    return ParticipantDetailOut(
        experiment_id=experiment_id,
        participant_id=participant_id,
        release_scope=release_scope,  # type: ignore[arg-type]
        snapshot=snapshot_dto(snap, request_generation),
        sources=reads.statuses(snap),
        participant=participant,
        plan=plan,
        occurrences=occurrences,
        mismatched_submissions=mismatched or [],
        submitted_without_plan=without_plan or [],
        unmatched=unmatched or [],
        coverage=CoverageDto(
            complete=not affected, affected_sources=affected, integrity_warning=integrity
        ),
        messages=[*source_messages(reads), *messages],
    )
