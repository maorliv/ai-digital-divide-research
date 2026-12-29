"""UT-1, UT-2 and UT-3: every participation rule under each profile, profile gating and the
dormant states, with contract-conforming fakes. No database is used."""

from dataclasses import replace
from uuid import uuid4

import pytest

from app.modules.monitoring.assumptions import CURRENT, DRAFTED, FULL_HISTORY
from app.modules.monitoring.classification import (
    ParticipantEvidence,
    ProgressRead,
    classify_participation,
)
from app.modules.monitoring.classification import ParticipationState as S
from app.modules.monitoring.evidence import (
    Binding,
    PlannedOccurrence,
    RosterRow,
    RunRecord,
    compute_counts,
    conflicting_confirmations,
)
from app.modules.monitoring.messages import state_class

EXP, PATH, REF, P = uuid4(), uuid4(), "r1", uuid4()
A1, A2, V1, V2, C1, C2 = (uuid4() for _ in range(6))
PLAN = {A1: PlannedOccurrence(A1, V1, C1), A2: PlannedOccurrence(A2, V2, C2)}
ROW = RosterRow(P, EXP, PATH, REF)
PROFILES = [CURRENT, DRAFTED, FULL_HISTORY]
NOW = object()  # the finish value is only tested for presence


def prog(act, state, **over):
    base = {
        "kind": "progress",
        "experiment_id": EXP,
        "participant_id": P,
        "path_id": PATH,
        "definition_ref": REF,
        "activity_id": act,
        "task_variant_id": V1 if act == A1 else V2,
        "condition_id": C1 if act == A1 else C2,
        "state": state,
    }
    return RunRecord(**{**base, **over})


def sub(act, **over):
    return replace(prog(act, None, kind="submission", submission_id=uuid4()), **over)


def ev(profile, *, rows=(), subs=(), plan=PLAN, finished=None, status="ok", row=ROW, **over):
    progress = ProgressRead(status, P, tuple(rows), finished)
    return ParticipantEvidence(
        row, profile, progress, None if subs is None else tuple(subs), plan, **over
    )


# (id, builder kwargs, expected per profile: name -> (state, rule))
CASES = [
    (
        "in_progress",
        dict(rows=[prog(A1, "in_progress")], subs=[]),
        {"current": (S.IN_PROGRESS, 7), "drafted": (S.IN_PROGRESS, 7)},
    ),
    (
        "in_progress_with_failed_submissions_read",
        dict(rows=[prog(A1, "in_progress")], subs=None),
        {"current": (S.IN_PROGRESS, 7), "drafted": (S.IN_PROGRESS, 7)},
    ),
    (
        "in_progress_after_finish",
        dict(rows=[prog(A1, "in_progress")], subs=[], finished=NOW),
        {"current": (S.IN_PROGRESS, 7), "drafted": (S.UNKNOWN, 4)},
    ),
    (
        "completed",
        dict(
            rows=[prog(A1, "completed"), prog(A2, "completed")],
            subs=[sub(A1), sub(A2)],
            finished=NOW,
        ),
        {"current": (S.UNKNOWN, 10), "drafted": (S.COMPLETED, 5)},
    ),
    (
        "completed_without_plan",
        dict(rows=[prog(A1, "completed")], subs=[sub(A1)], plan=None, finished=NOW),
        {"current": (S.UNKNOWN, 10), "drafted": (S.COMPLETED, 5)},
    ),
    (
        "completed_with_failed_submissions_read",
        dict(rows=[prog(A1, "completed"), prog(A2, "completed")], subs=None, finished=NOW),
        {"current": (S.UNKNOWN, 10), "drafted": (S.COMPLETED, 5)},
    ),
    (
        "n_of_n_without_finish_is_not_completion",
        dict(rows=[prog(A1, "completed"), prog(A2, "completed")], subs=[sub(A1), sub(A2)]),
        {"current": (S.UNKNOWN, 10), "drafted": (S.UNKNOWN, 10)},
    ),
    (
        "finish_with_unfinished_plan",
        dict(rows=[prog(A1, "completed")], subs=[sub(A1)], finished=NOW),
        {"current": (S.UNKNOWN, 10), "drafted": (S.UNKNOWN, 4)},
    ),
    (
        "between_activities",
        dict(rows=[prog(A1, "completed")], subs=[sub(A1)]),
        {"current": (S.UNKNOWN, 10), "drafted": (S.IN_PROGRESS, 8)},
    ),
    (
        "between_activities_without_plan",
        dict(rows=[prog(A1, "completed")], subs=[sub(A1)], plan=None),
        {"current": (S.UNKNOWN, 10), "drafted": (S.UNKNOWN, 10)},
    ),
    (
        "between_activities_submissions_unavailable",
        dict(rows=[prog(A1, "completed")], subs=None),
        {"current": (S.UNKNOWN, 10), "drafted": (S.UNKNOWN, 10)},
    ),
    (
        "not_started",
        dict(rows=[], subs=[]),
        {"current": (S.UNKNOWN, 10), "drafted": (S.NOT_STARTED, 9)},
    ),
    (
        "no_rows_submissions_unavailable",
        dict(rows=[], subs=None),
        {"current": (S.UNKNOWN, 10), "drafted": (S.UNKNOWN, 10)},
    ),
    (
        "no_rows_but_a_submission",
        dict(rows=[], subs=[sub(A1)]),
        {"current": (S.UNKNOWN, 10), "drafted": (S.UNKNOWN, 4)},
    ),
    (
        "no_rows_after_finish",
        dict(rows=[], subs=[], finished=NOW),
        {"current": (S.UNKNOWN, 10), "drafted": (S.UNKNOWN, 4)},
    ),
    (
        "progress_read_failed",
        dict(status="failed", subs=[]),
        {"current": (S.UNKNOWN, 3), "drafted": (S.UNKNOWN, 3)},
    ),
    (
        "assigned_participant_not_found",
        dict(status="not_found", subs=[]),
        {"current": (S.UNKNOWN, 4), "drafted": (S.UNKNOWN, 4)},
    ),
    (
        "provider_not_started_row",
        dict(rows=[prog(A1, "not_started")], subs=[]),
        {"current": (S.UNKNOWN, 4), "drafted": (S.UNKNOWN, 4)},
    ),
    (
        "unrecognized_state",
        dict(rows=[prog(A1, "paused")], subs=[]),
        {"current": (S.UNKNOWN, 4), "drafted": (S.UNKNOWN, 4)},
    ),
    (
        "duplicate_rows",
        dict(rows=[prog(A1, "in_progress"), prog(A1, "in_progress")], subs=[]),
        {"current": (S.UNKNOWN, 4), "drafted": (S.UNKNOWN, 4)},
    ),
    (
        "row_path_differs",
        dict(rows=[prog(A1, "in_progress", path_id=uuid4())], subs=[]),
        {"current": (S.UNKNOWN, 4), "drafted": (S.UNKNOWN, 4)},
    ),
    (
        "row_reference_differs",
        dict(rows=[prog(A1, "in_progress", definition_ref="r2")], subs=[]),
        {"current": (S.UNKNOWN, 4), "drafted": (S.UNKNOWN, 4)},
    ),
    (
        "completed_row_without_submission",
        dict(rows=[prog(A1, "completed")], subs=[]),
        {"current": (S.UNKNOWN, 4), "drafted": (S.UNKNOWN, 4)},
    ),
    (
        "conflicting_confirmations",
        dict(rows=[prog(A1, "completed")], subs=[sub(A1), sub(A1, condition_id=uuid4())]),
        {"current": (S.UNKNOWN, 4), "drafted": (S.UNKNOWN, 4)},
    ),
    (
        "unassigned",
        dict(row=replace(ROW, path_id=None, definition_ref=None), status="failed"),
        {"current": (S.UNASSIGNED, 2), "drafted": (S.UNASSIGNED, 2)},
    ),
    (
        "participation_ended",
        dict(rows=[prog(A1, "completed")], subs=[sub(A1)], participation_ended=True),
        {"current": (S.ENDED_WITHOUT_COMPLETION, 6), "drafted": (S.ENDED_WITHOUT_COMPLETION, 6)},
    ),
]


@pytest.mark.parametrize("profile", PROFILES, ids=lambda p: p.name)
@pytest.mark.parametrize(("kwargs", "expected"), [c[1:] for c in CASES], ids=[c[0] for c in CASES])
def test_rule_under_each_profile(profile, kwargs, expected):
    # `full_history` adds only history capabilities, so it behaves as `drafted` here.
    state, rule = expected["current" if profile is CURRENT else "drafted"]
    result = classify_participation(ev(profile, **kwargs))
    assert (result.state, result.rule) == (state, rule)
    if state is S.UNKNOWN:
        assert result.reason is not None
        # Every unknown names what is missing, or the conflict that blocks it.
        assert result.missing or result.conflicts


@pytest.mark.parametrize("profile", PROFILES, ids=lambda p: p.name)
@pytest.mark.parametrize("state", ["failed", "incomplete", "timed_out"])
def test_terminal_not_completed_occurrence_alone_never_decides(profile, state):  # UT-3
    result = classify_participation(ev(profile, rows=[prog(A1, state)], subs=[]))
    assert result.state is S.UNKNOWN
    assert "participation_level_evidence" in result.missing


@pytest.mark.parametrize("profile", PROFILES, ids=lambda p: p.name)
def test_failed_latest_after_completed_is_unknown(profile):  # UT-3, 4.16
    rows = [prog(A1, "completed"), prog(A2, "timed_out")]
    result = classify_participation(ev(profile, rows=rows, subs=[sub(A1)]))
    assert result.state is S.UNKNOWN


@pytest.mark.parametrize("profile", PROFILES, ids=lambda p: p.name)
def test_partial_output_alone_is_not_a_state(profile):  # UT-3
    partial = prog(A1, None, kind="partial_output")
    result = classify_participation(ev(profile, rows=[prog(A1, "failed"), partial], subs=[]))
    assert result.state is S.UNKNOWN


@pytest.mark.parametrize("profile", PROFILES, ids=lambda p: p.name)
def test_failed_occurrence_does_not_override_an_in_progress_row(profile):  # UT-3
    rows = [prog(A1, "failed"), prog(A2, "in_progress")]
    assert classify_participation(ev(profile, rows=rows, subs=[])).state is S.IN_PROGRESS


@pytest.mark.parametrize("profile", PROFILES, ids=lambda p: p.name)
def test_failed_progress_read_is_unknown_even_with_earlier_evidence(profile):  # DG-14
    result = classify_participation(
        ev(profile, rows=[prog(A1, "in_progress")], subs=[], status="failed")
    )
    assert (result.state, result.reason) == (S.UNKNOWN, "progress_read_failed")


@pytest.mark.parametrize("profile", PROFILES, ids=lambda p: p.name)
def test_an_unobtained_progress_read_is_unknown(profile):
    evidence = replace(ev(profile, subs=[]), progress=None)
    assert classify_participation(evidence).rule == 3


@pytest.mark.parametrize("profile", PROFILES, ids=lambda p: p.name)
def test_a_lock_is_never_a_start_and_silence_is_never_a_state(profile):
    # The roster row carries a path and a reference (the lock leaves no other trace), and Runtime
    # reports nothing and has no completeness guarantee under `current`.
    result = classify_participation(ev(profile, rows=[], subs=[]))
    if profile is CURRENT:
        assert result.state is S.UNKNOWN
        assert "progress_completeness" in result.missing


@pytest.mark.parametrize("profile", PROFILES, ids=lambda p: p.name)
def test_foreign_records_are_never_attached_and_block_not_started(profile):
    foreign = prog(A1, "in_progress", participant_id=uuid4())
    result = classify_participation(ev(profile, rows=[foreign], subs=[]))
    assert result.state is S.UNKNOWN
    assert "clean_read" in result.missing


@pytest.mark.parametrize("profile", PROFILES, ids=lambda p: p.name)
def test_excluded_submission_read_record_blocks_not_started(profile):
    other_experiment = sub(A1, experiment_id=uuid4())
    assert classify_participation(ev(profile, subs=[other_experiment])).state is S.UNKNOWN


@pytest.mark.parametrize("profile", PROFILES, ids=lambda p: p.name)
def test_envelope_of_another_participant_is_not_evidence(profile):
    evidence = ev(profile, rows=[prog(A1, "in_progress")], subs=[])
    evidence = replace(evidence, progress=replace(evidence.progress, participant_id=uuid4()))
    result = classify_participation(evidence)
    assert result.state is S.UNKNOWN and "progress_envelope_match" in result.missing


def test_all_completed_names_the_missing_runtime_end():  # MC-19
    rows = [prog(A1, "completed"), prog(A2, "completed")]
    result = classify_participation(ev(DRAFTED, rows=rows, subs=[sub(A1), sub(A2)]))
    assert result.state is S.UNKNOWN
    assert "participation_end_reported_by_runtime" in result.missing
    assert result.all_planned_confirmed and state_class(result) == "MC-19"


def test_one_of_two_submitted_with_a_failed_submissions_read_is_mc8_not_mc19():
    rows = [prog(A1, "completed")]
    result = classify_participation(ev(DRAFTED, rows=rows, subs=None))
    assert result.state is S.UNKNOWN and not result.all_planned_confirmed
    assert state_class(result) == "MC-8"


def test_completed_states_what_was_not_checked():
    result = classify_participation(
        ev(DRAFTED, rows=[prog(A1, "completed")], subs=None, plan=None, finished=NOW)
    )
    assert result.state is S.COMPLETED
    assert "plan_or_submissions_unchecked" in result.evidence


def test_checked_completion_does_not_carry_the_unchecked_note():
    rows = [prog(A1, "completed"), prog(A2, "completed")]
    result = classify_participation(ev(DRAFTED, rows=rows, subs=[sub(A1), sub(A2)], finished=NOW))
    assert result.evidence == ("session_finished_at",)


def test_contradiction_under_per_source_is_marked_as_possible_skew():
    skewed = ev(DRAFTED, rows=[prog(A1, "completed")], subs=[], per_source=True)
    result = classify_participation(skewed)
    assert (result.state, result.possible_read_skew) == (S.UNKNOWN, True)
    assert not classify_participation(replace(skewed, per_source=False)).possible_read_skew


def test_in_progress_evidence_never_claims_activity():
    result = classify_participation(ev(DRAFTED, rows=[prog(A1, "in_progress")], subs=[]))
    assert result.evidence == ("in_progress_row",)


def test_classification_is_pure_and_repeatable():
    evidence = ev(DRAFTED, rows=[prog(A1, "completed")], subs=[sub(A1)])
    assert classify_participation(evidence) == classify_participation(evidence)


@pytest.mark.parametrize("profile", [DRAFTED, FULL_HISTORY], ids=lambda p: p.name)
@pytest.mark.parametrize(
    "bad",
    [
        prog(A1, "in_progress", condition_id=C2),
        prog(A1, "in_progress", task_variant_id=V2),
        prog(uuid4(), "in_progress"),
    ],
    ids=["other_condition", "other_variant", "unplanned_activity"],
)
def test_a_progress_row_that_does_not_match_the_plan_supports_no_state(profile, bad):
    result = classify_participation(ev(profile, rows=[bad], subs=[]))
    assert (result.state, result.rule) == (S.UNKNOWN, 4)
    assert result.conflicts == ("progress_differs_from_plan",)


def test_completion_is_not_supported_by_a_row_of_another_condition():
    rows = [prog(A1, "completed", condition_id=C2), prog(A2, "completed")]
    result = classify_participation(ev(DRAFTED, rows=rows, subs=[sub(A1), sub(A2)], finished=NOW))
    assert (result.state, result.rule) == (S.UNKNOWN, 4)


def test_a_row_is_not_compared_with_an_unavailable_plan():
    rows = [prog(A1, "in_progress", condition_id=C2)]
    assert classify_participation(ev(DRAFTED, rows=rows, subs=[], plan=None)).rule == 7


@pytest.mark.parametrize("profile", PROFILES, ids=lambda p: p.name)
@pytest.mark.parametrize("plan", [PLAN, None], ids=["plan", "no_plan"])
def test_distinct_confirmations_of_one_activity_conflict_even_when_identical(profile, plan):
    subs = [sub(A1), sub(A1)]
    result = classify_participation(ev(profile, rows=[prog(A1, "completed")], subs=subs, plan=plan))
    assert (result.state, result.rule) == (S.UNKNOWN, 4)
    assert result.conflicts == ("conflicting_confirmations",)
    assert conflicting_confirmations(subs) == {A1}


def test_repeated_delivery_of_one_confirmation_is_not_a_conflict():
    once, other = sub(A1), sub(A2)
    result = classify_participation(
        ev(
            DRAFTED,
            rows=[prog(A1, "completed"), prog(A2, "completed")],
            subs=[once, once, other],
            finished=NOW,
        )
    )
    assert (result.state, result.rule, result.conflicts) == (S.COMPLETED, 5, ())
    assert conflicting_confirmations([once, once, other]) == frozenset()


@pytest.mark.parametrize(
    "subs, confirmed",
    [
        ([sub(A1), sub(A1)], 1),
        ([sub(A1), sub(A1, condition_id=C2)], 1),
        ([sub(A1, condition_id=C2), sub(A1, condition_id=C2)], 0),
    ],
    ids=["both_match", "one_matches", "none_matches"],
)
def test_distinct_confirmations_keep_the_deduplicated_count(subs, confirmed):
    assert compute_counts(Binding(EXP, P), ROW, PLAN, subs).confirmed == confirmed
    assert conflicting_confirmations(subs) == {A1}


@pytest.mark.parametrize("profile", PROFILES, ids=lambda p: p.name)
@pytest.mark.parametrize("plan", [PLAN, None], ids=["plan", "no_plan"])
@pytest.mark.parametrize("over", [{"condition_id": C2}, {"task_variant_id": V2}])
def test_a_submission_that_records_another_configuration_than_its_row_conflicts(
    profile, plan, over
):
    rows, subs = [prog(A1, "completed")], [sub(A1, **over)]
    result = classify_participation(ev(profile, rows=rows, subs=subs, plan=plan))
    assert (result.state, result.rule) == (S.UNKNOWN, 4)
    assert "rows_and_submissions_disagree" in result.conflicts
