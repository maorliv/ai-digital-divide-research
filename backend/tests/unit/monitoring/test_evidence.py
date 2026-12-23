from dataclasses import replace
from uuid import uuid4

from app.modules.monitoring.evidence import (
    Binding,
    PlannedOccurrence,
    RosterRow,
    RunRecord,
    RunRecordClass,
    Scope,
    classify_runtime_record,
    full_match,
    runtime_scope,
)

EXP, PATH_A, PATH_B = uuid4(), uuid4(), uuid4()
ACT, VARIANT, COND = uuid4(), uuid4(), uuid4()
PLANNED = PlannedOccurrence(ACT, VARIANT, COND)
PLAN = {ACT: PLANNED}


def row(participant_id, path=PATH_A, ref="r1"):
    return RosterRow(participant_id, EXP, path, ref)


def rec(participant_id, kind="submission", **over):
    base = RunRecord(kind, EXP, participant_id, PATH_A, "r1", ACT, VARIANT, COND)
    return replace(base, **over)


A, B = uuid4(), uuid4()


def classify(record, participant=A, roster=None, plan=PLAN, bound=True):
    binding = Binding(EXP, participant if bound else None)
    return classify_runtime_record(record, binding, roster, plan)


def test_matching_record_is_matched():
    assert classify(rec(A), roster=row(A)) is RunRecordClass.MATCHED


def test_participants_sharing_activity_id_are_isolated():
    # B's record carries the same activity_id and path; it never attaches to A.
    assert runtime_scope(rec(B), Binding(EXP, A)) is Scope.EXCLUDED
    assert classify(rec(B), participant=A, roster=row(A)) is RunRecordClass.EXCLUDED
    # In the bulk read each record attaches only to the roster row of its own participant.
    assert classify(rec(B), roster=row(B), bound=False) is RunRecordClass.MATCHED
    assert classify(rec(B), roster=row(A), bound=False) is RunRecordClass.UNMATCHED


def test_path_mismatch_with_resolved_plan_is_mismatched_not_counted():
    assert classify(rec(A, path_id=PATH_B), roster=row(A)) is RunRecordClass.MISMATCHED_SUBMISSION


def test_different_reference_is_not_silently_selected():
    r = rec(A, definition_ref="r2")
    assert not full_match(r, row(A), PLANNED)
    assert classify(r, roster=row(A)) is RunRecordClass.MISMATCHED_SUBMISSION
    assert classify(replace(r, kind="progress"), roster=row(A)) is RunRecordClass.UNMATCHED


def test_partial_output_with_different_condition_is_unmatched():
    r = rec(A, kind="partial_output", condition_id=uuid4())
    assert classify(r, roster=row(A)) is RunRecordClass.UNMATCHED


def test_unknown_activity_or_variant_fails_the_match():
    assert (
        classify(rec(A, activity_id=uuid4()), roster=row(A)) is RunRecordClass.MISMATCHED_SUBMISSION
    )
    assert (
        classify(rec(A, task_variant_id=uuid4()), roster=row(A))
        is RunRecordClass.MISMATCHED_SUBMISSION
    )


def test_unresolved_plan_with_progress_row_is_occurrence_evidence():
    r = rec(A, kind="progress")
    assert classify(r, roster=row(A), plan=None) is RunRecordClass.OCCURRENCE_EVIDENCE
    off_path = rec(A, kind="progress", path_id=PATH_B)
    assert classify(off_path, roster=row(A), plan=None) is RunRecordClass.UNMATCHED


def test_unresolved_plan_submission_is_verified_only_when_consistent():
    assert (
        classify(rec(A), roster=row(A), plan=None) is RunRecordClass.VERIFIED_SUBMITTED_OCCURRENCE
    )
    assert classify(rec(A), roster=row(A, path=None), plan=None) is RunRecordClass.UNMATCHED
    assert classify(rec(A, path_id=PATH_B), roster=row(A), plan=None) is RunRecordClass.UNMATCHED


def test_record_without_experiment_id_is_excluded_even_for_a_roster_member():
    r = rec(A, experiment_id=None)
    assert classify(r, roster=row(A)) is RunRecordClass.EXCLUDED
    assert classify(r, roster=row(A), bound=False) is RunRecordClass.EXCLUDED


def test_record_of_another_experiment_is_excluded():
    assert classify(rec(A, experiment_id=uuid4()), roster=row(A)) is RunRecordClass.EXCLUDED


def test_participant_not_on_roster_is_unmatched():
    assert classify(rec(B), roster=None, bound=False) is RunRecordClass.UNMATCHED


# --- 2.2 withholding and 2.3 counts ---
from app.modules.monitoring.evidence import (  # noqa: E402
    compute_counts,
    partition_records,
    plan_free_conflicts,
)

SENTINEL = "SENTINEL-FOREIGN"


def test_foreign_records_are_withheld_without_trace():
    other_exp = uuid4()
    records = [
        rec(A, experiment_id=other_exp, definition_ref=SENTINEL),
        rec(A, experiment_id=None, definition_ref=SENTINEL),
        rec(B),  # another roster participant, per-participant load of A
    ]
    p = partition_records(records, Binding(EXP, A), {A: row(A), B: row(B)}, {A: PLAN, B: PLAN})
    assert p.integrity_warning
    assert not (p.matched or p.mismatched_submissions or p.unmatched)
    assert SENTINEL not in repr(p)


def test_unknown_participant_and_mismatches_are_sectioned_not_matched():
    stranger = uuid4()
    records = [
        rec(stranger),
        rec(A, condition_id=uuid4()),
        rec(A, path_id=PATH_B),
        rec(A, kind="progress", definition_ref="r2"),
    ]
    p = partition_records(records, Binding(EXP, None), {A: row(A)}, {A: PLAN})
    assert not p.matched
    assert len(p.mismatched_submissions) == 2
    assert len(p.unmatched) == 2
    assert not p.integrity_warning


def test_no_plan_progress_row_is_evidence_and_inconsistent_submission_is_unmatched():
    records = [rec(A, kind="progress"), rec(A, path_id=PATH_B)]
    p = partition_records(records, Binding(EXP, A), {A: row(A)}, {A: None})
    assert len(p.occurrence_evidence) == 1
    assert len(p.unmatched) == 1


def test_plan_free_conflicts():
    done = rec(A, kind="progress", state="completed")
    started = rec(A, kind="progress", state="in_progress")
    sub = rec(A)
    assert plan_free_conflicts([done], [sub], progress_complete=True) == frozenset()
    assert plan_free_conflicts([], [sub], progress_complete=True) == {ACT}
    assert plan_free_conflicts([], [sub], progress_complete=False) == frozenset()
    assert plan_free_conflicts([started], [sub], progress_complete=True) == {ACT}
    assert plan_free_conflicts([done], [], progress_complete=True) == {ACT}


def counts(subs, plan=PLAN, roster=True):
    return compute_counts(Binding(EXP, A), row(A) if roster else None, plan, subs)


def test_repeated_delivery_counts_once_and_is_flagged():
    sid = uuid4()
    c = counts([rec(A, submission_id=sid), rec(A, submission_id=sid)])
    assert (c.planned, c.confirmed) == (1, 1)
    assert c.repeated_submission_ids == {sid}


def test_distinct_ids_one_matching_counts_once_none_matching_counts_zero():
    good, bad = rec(A, submission_id=uuid4()), rec(A, submission_id=uuid4(), condition_id=uuid4())
    assert counts([good, bad]).confirmed == 1
    assert counts([bad, replace(bad, submission_id=uuid4())]).confirmed == 0


def test_repeated_variant_counts_per_position():
    act2 = uuid4()
    plan = {ACT: PLANNED, act2: PlannedOccurrence(act2, VARIANT, COND)}
    c = counts([rec(A, submission_id=uuid4())], plan=plan)
    assert (c.planned, c.confirmed, c.show_fraction) == (2, 1, True)


def test_empty_plan_unassigned_and_failed_read_are_unknown_not_zero():
    empty = counts([], plan={})
    assert empty.planned is None and not empty.show_fraction
    assert counts([], roster=False).confirmed is None
    failed = counts(None)
    assert failed.confirmed is None and failed.planned == 1 and not failed.show_fraction


def test_enrolled_participant_without_a_path_has_unknown_counts():
    # An unassigned participant still has a roster row; its path is what is absent (6.7).
    for plan in (None, PLAN):
        c = compute_counts(Binding(EXP, A), row(A, path=None, ref=None), plan, [])
        assert (c.planned, c.confirmed, c.submitted_without_plan) == (None, None, None)
        assert c.show_fraction is False


def test_unavailable_plan_counts_submitted_occurrences_without_fraction():
    c = counts([rec(A, submission_id=uuid4()), rec(A, submission_id=uuid4())], plan=None)
    assert (c.planned, c.confirmed, c.submitted_without_plan) == (None, None, 1)
    assert not c.show_fraction


def test_progress_and_partial_output_never_receive_credit():
    subs = [rec(A, kind="progress", state="completed"), rec(A, kind="partial_output")]
    c = counts(subs)
    assert (c.planned, c.confirmed) == (1, 0)
    assert counts(subs, plan=None).submitted_without_plan == 0


def test_repeated_ids_ignore_foreign_and_out_of_scope_records():
    sid, foreign = uuid4(), uuid4()
    subs = [
        rec(A, submission_id=sid),
        rec(B, submission_id=foreign),
        rec(B, submission_id=foreign),
        rec(A, experiment_id=uuid4(), submission_id=foreign),
        rec(A, experiment_id=uuid4(), submission_id=foreign),
        rec(A, kind="progress", submission_id=foreign),
        rec(A, kind="progress", submission_id=foreign),
    ]
    for plan in (PLAN, None):
        c = counts(subs, plan=plan)
        assert c.repeated_submission_ids == frozenset()
    assert counts(subs + [rec(A, submission_id=sid)]).repeated_submission_ids == {sid}
