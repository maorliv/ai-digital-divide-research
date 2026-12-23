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
