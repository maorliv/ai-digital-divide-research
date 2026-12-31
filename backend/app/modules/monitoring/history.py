"""Recorded conversation history, the L3 load (Spec 05 design, "Full V1 conversation history").

One snapshot with the roster, the plan, progress, the participant's submission identifiers and
the recorded messages. A message is attached to an occurrence, listed as unmatched or withheld,
never guessed. `decide` is the pure message decision table. `build_history` orders the reads and
shapes the response. The load changes no record and never claims that a response was generated,
lost, failed or delivered (16.12).
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any, Literal
from uuid import UUID

from app.modules.monitoring import gateways as gw
from app.modules.monitoring.assembly import (
    Reads,
    marker,
    progress_record,
    roster_row,
    snapshot_dto,
    source_messages,
    submission_record,
)
from app.modules.monitoring.assumptions import Capability, ContractProfile
from app.modules.monitoring.detail import _read_plan, _reference
from app.modules.monitoring.errors import (
    ExperimentNotFoundForMonitoring,
    ParticipantNotInExperiment,
)
from app.modules.monitoring.evidence import Binding, Scope, runtime_scope
from app.modules.monitoring.gateways import Failed, NotFound, Ok, Providers
from app.modules.monitoring.schemas import (
    HistoryMessageDto,
    HistoryOut,
    HistoryReason,
    HistorySourceName,
    HistorySourceStatus,
    MessageDto,
    OccurrenceHistoryDto,
    UnmatchedMessageDto,
)
from app.modules.monitoring.snapshot import ReadSnapshot

HISTORY_SOURCES: tuple[HistorySourceName, ...] = (
    "roster",
    "plan",
    "progress",
    "submissions",
    "interactions",
)


@dataclass(frozen=True)
class LinkCheck:
    """Result of the defensive link check of this load (at most one confirmed submission per
    participant and `activity_id`). Only identifiers are kept, never an answer."""

    status: Literal["ok", "unavailable", "tainted", "not_read"]
    # activity_id -> distinct submission ids. Meaningful only when `status` is "ok".
    submission_ids: Mapping[UUID, frozenset[UUID]] = field(default_factory=dict)


@dataclass(frozen=True)
class HistoryInputs:
    participant_id: UUID
    guarantees: bool  # linkage_guarantees in the profile
    pairing: bool  # pairing_guarantee in the profile (XD-9)
    # Verified occurrences: a planned occurrence or one with a Runtime record of the participant.
    verified: Mapping[UUID, int | None]
    # The plan or the progress read succeeded, so "matches no occurrence" has a meaning.
    decidable: bool
    link: LinkCheck
    # None when the interaction read failed or was not made.
    records: Sequence[Any] | None


@dataclass(frozen=True)
class Decision:
    occurrences: list[OccurrenceHistoryDto]
    unmatched: list[UnmatchedMessageDto]
    integrity_warning: bool


def _position_order(item: tuple[UUID, int | None]) -> tuple[bool, int, str]:
    return (item[1] is None, item[1] or 0, str(item[0]))


def decide(i: HistoryInputs) -> Decision:
    ordered = sorted(i.verified.items(), key=_position_order)
    integrity = i.link.status == "tainted"

    reason: HistoryReason | None = None
    if not i.guarantees:
        # Without the guarantees every message is withheld from every view (16.16).
        reason, integrity = "guarantees_absent", True
    elif i.link.status in ("unavailable", "tainted"):
        reason = "link_check_unavailable"
    if reason is not None:
        return Decision(
            [_withheld(aid, pos, reason, "not_read") for aid, pos in ordered], [], integrity
        )

    read_status: Literal["succeeded", "failed"] = "failed" if i.records is None else "succeeded"
    accepted = [r for r in i.records or () if r.participant_id == i.participant_id]
    # A record of another participant taints the whole read: an empty group could be misdirected.
    tainted = len(accepted) != len(i.records or ())
    integrity = integrity or tainted
    by_activity: dict[UUID, list[Any]] = {}
    for record in accepted:
        by_activity.setdefault(record.activity_id, []).append(record)

    occurrences: list[OccurrenceHistoryDto] = []
    for aid, pos in ordered:
        if len(i.link.submission_ids.get(aid, ())) >= 2:
            occurrences.append(_withheld(aid, pos, "ambiguous_confirmations", read_status))
        elif i.records is None:
            occurrences.append(_group(aid, pos, "failed", "MC-2"))
        elif messages := by_activity.get(aid):
            ordered_messages = _with_pairing(
                [_message(r) for r in sorted(messages, key=lambda r: r.sequence)], i.pairing
            )
            occurrences.append(
                _group(
                    aid,
                    pos,
                    "succeeded",
                    "MC-21",
                    messages=ordered_messages,
                    count=None if tainted else len(ordered_messages),
                )
            )
        elif tainted:
            occurrences.append(_withheld(aid, pos, "tainted_read", read_status))
        else:
            occurrences.append(_group(aid, pos, "succeeded", "MC-3", count=0))

    unmatched: list[UnmatchedMessageDto] = []
    outside = sorted(
        (r for aid, rs in by_activity.items() if aid not in i.verified for r in rs),
        key=lambda r: (str(r.activity_id), r.sequence),
    )
    if outside and i.decidable:
        unmatched = [
            UnmatchedMessageDto(sequence=r.sequence, sender=r.sender, created_at=r.created_at)
            for r in outside
        ]
    elif outside:
        integrity = True  # not decidable: withheld, only the generic warning remains
    return Decision(occurrences, unmatched, integrity)


def _with_pairing(messages: list[HistoryMessageDto], pairing: bool) -> list[HistoryMessageDto]:
    """Only under the pairing guarantee, a participant message with no assistant message directly
    after it is flagged. Without it nothing is said about a missing response (16.11), and a
    stored unanswered message stays in the list either way (16.9)."""
    if not pairing:
        return messages
    for current, following in zip(messages, [*messages[1:], None], strict=True):
        if current.sender == "participant" and (
            following is None or following.sender != "assistant"
        ):
            current.unanswered = True
    return messages


def _message(r: Any) -> HistoryMessageDto:
    return HistoryMessageDto(
        interaction_id=r.interaction_id,
        sequence=r.sequence,
        sender=r.sender,
        content=r.content,  # exactly as persisted: no trimming, merging or completion
        created_at=r.created_at,
    )


def _group(
    aid: UUID,
    position: int | None,
    read_status: Literal["succeeded", "failed"],
    message_class: Literal["MC-2", "MC-3", "MC-21"],
    messages: list[HistoryMessageDto] | None = None,
    count: int | None = None,
) -> OccurrenceHistoryDto:
    return OccurrenceHistoryDto(
        activity_id=aid,
        position=position,
        verification="verified",
        read_status=read_status,
        message_class=message_class,
        message_count=count,
        messages=messages or [],
    )


def _withheld(
    aid: UUID,
    position: int | None,
    reason: HistoryReason,
    read_status: Literal["succeeded", "failed", "not_read"],
) -> OccurrenceHistoryDto:
    # No empty claim and no content: the conversation cannot be verified (MC-4).
    return OccurrenceHistoryDto(
        activity_id=aid,
        position=position,
        verification="not_verifiable",
        read_status=read_status,
        reason=reason,
        message_class="MC-4",
    )


def build_history(
    snap: ReadSnapshot,
    providers: Providers,
    profile: ContractProfile,
    experiment_id: UUID,
    participant_id: UUID,
    release_scope: str,
    request_generation: int | None = None,
) -> HistoryOut:
    reads = Reads()
    roster = reads.watch("roster", gw.list_participants(snap, providers, experiment_id))
    if isinstance(roster, NotFound):
        raise ExperimentNotFoundForMonitoring
    if isinstance(roster, Failed):
        # Membership is not established: nothing else is read and no message is shown.
        return _response(
            snap, reads, experiment_id, participant_id, release_scope, request_generation,
            verified=False, decision=None,
        )  # fmt: skip
    item = next((r for r in roster.value if r.participant_id == participant_id), None)
    if item is None:
        raise ParticipantNotInExperiment
    row = roster_row(experiment_id, item)
    binding = Binding(experiment_id, participant_id)
    guarantees = profile.has(Capability.LINKAGE_GUARANTEES)

    # Progress, then the id-only link check, then the plan (a Runtime-derived reference needs
    # both), then the messages.
    progress_acts: list[Any] = []
    progress_ok = False
    integrity = False
    if row.path_id is not None:
        outcome = reads.watch("progress", gw.get_progress(snap, providers, participant_id))
        if isinstance(outcome, Ok):
            if outcome.value.participant_id == participant_id:
                progress_ok = True
                progress_acts = list(outcome.value.activities)
            else:
                integrity = True  # a result for another participant is excluded whole
    in_scope_acts = [
        a
        for a in progress_acts
        if runtime_scope(progress_record(participant_id, a), binding) is Scope.IN_SCOPE
    ]
    integrity = integrity or len(in_scope_acts) != len(progress_acts)

    link, linked = LinkCheck("not_read"), []
    if guarantees:
        link, linked = _link_check(snap, providers, reads, binding)

    plan_activities: list[Any] = []
    plan_resolved = False
    if row.path_id is not None:
        ref, ref_source, ref_cause = _reference(
            row, experiment_id, participant_id, in_scope_acts, linked
        )
        plan_activities, plan_dto = _read_plan(
            snap, providers, profile, experiment_id, row, ref, ref_source, ref_cause, reads
        )
        plan_resolved = plan_dto.status == "resolved"

    verified: dict[UUID, int | None] = {a.activity_id: a.position for a in in_scope_acts}
    verified.update({s.activity_id: None for s in linked if s.activity_id not in verified})
    verified.update({a.activity_id: a.position for a in plan_activities})

    records: list[Any] | None = None
    if guarantees and link.status == "ok":
        outcome = reads.watch("interactions", gw.list_interactions(snap, providers, participant_id))
        records = list(outcome.value) if isinstance(outcome, Ok) else None

    decision = decide(
        HistoryInputs(
            participant_id=participant_id,
            guarantees=guarantees,
            pairing=profile.has(Capability.PAIRING_GUARANTEE),
            verified=verified,
            decidable=plan_resolved or progress_ok,
            link=link,
            records=records,
        )
    )
    if integrity:
        decision = Decision(decision.occurrences, decision.unmatched, True)
    return _response(
        snap, reads, experiment_id, participant_id, release_scope, request_generation,
        verified=True, decision=decision,
    )  # fmt: skip


def _link_check(
    snap: ReadSnapshot, providers: Providers, reads: Reads, binding: Binding
) -> tuple[LinkCheck, list[Any]]:
    """Reads the participant's confirmed submissions and keeps only `(activity_id,
    submission_id)`. A record outside the binding taints the check."""
    outcome = reads.watch(
        "submissions",
        gw.list_submissions(snap, providers, binding.experiment_id, binding.participant_id),
    )
    if not isinstance(outcome, Ok):
        return LinkCheck("unavailable"), []
    ids: dict[UUID, set[UUID]] = {}
    kept: list[Any] = []
    for s in outcome.value:
        if runtime_scope(submission_record(s), binding) is not Scope.IN_SCOPE:
            return LinkCheck("tainted"), []
        ids.setdefault(s.activity_id, set()).update((s.submission_id,))
        kept.append(s)
    return LinkCheck("ok", {a: frozenset(v) for a, v in ids.items()}), kept


def _statuses(snap: ReadSnapshot, reads: Reads) -> list[HistorySourceStatus]:
    result = []
    for source in HISTORY_SOURCES:
        count, failed = reads.reads.get(source, 0), reads.failed.get(source, 0)
        status = "not_applicable" if count == 0 else "unavailable" if failed else "current"
        result.append(
            HistorySourceStatus(
                source=source,
                status=status,
                read_marker=None if count == failed else marker(snap, source),
                cause=reads.cause.get(source),  # type: ignore[arg-type]
            )
        )
    return result


def _response(
    snap: ReadSnapshot,
    reads: Reads,
    experiment_id: UUID,
    participant_id: UUID,
    release_scope: str,
    request_generation: int | None,
    *,
    verified: bool,
    decision: Decision | None,
) -> HistoryOut:
    messages: list[MessageDto] = []
    if decision is not None and decision.integrity_warning:
        messages.append(MessageDto(message_class="MC-22"))
    if decision is not None and decision.unmatched:
        messages.append(MessageDto(message_class="MC-24"))
    messages.extend(m for m in source_messages(reads))
    return HistoryOut(
        experiment_id=experiment_id,
        participant_id=participant_id,
        release_scope=release_scope,  # type: ignore[arg-type]
        snapshot=snapshot_dto(snap, request_generation),
        sources=_statuses(snap, reads),
        participant_verified=verified,
        occurrences=None if decision is None else decision.occurrences,
        unmatched_messages=[] if decision is None else decision.unmatched,
        integrity_warning=decision is not None and decision.integrity_warning,
        messages=messages,
    )
