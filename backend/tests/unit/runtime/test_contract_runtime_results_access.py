"""Provided contract `runtime-results-access.md`: result fields, value sets and error names."""

from typing import get_args

from app.modules.runtime import gateways
from app.modules.runtime.schemas import (
    Measurement,
    Progress,
    ProgressActivity,
    StartedActivityState,
    SubmissionRecord,
)

EXPERIENCED_CONFIGURATION = {
    "experiment_id",
    "path_id",
    "definition_ref",
    "task_variant_id",
    "condition_id",
}


def test_submission_fields_match_the_contract():
    assert set(SubmissionRecord.model_fields) == EXPERIENCED_CONFIGURATION | {
        "participant_id",
        "activity_id",
        "submission_id",
        "submitted_at",
        "duration_ms",
        "raw_output",
    }


def test_progress_fields_match_the_contract_without_pre_start_failures_in_v1():
    assert set(Progress.model_fields) == {"participant_id", "activities", "session_finished_at"}


def test_progress_row_fields_match_the_contract():
    assert set(ProgressActivity.model_fields) == EXPERIENCED_CONFIGURATION | {
        "activity_id",
        "position",
        "state",
        "started_at",
        "ended_at",
        "duration_ms",
        "measurement",
        "partial_output",
    }


def test_progress_row_states_exclude_not_started():
    assert set(get_args(StartedActivityState)) == {
        "in_progress",
        "completed",
        "timed_out",
        "incomplete",
        "failed",
    }


def test_measurement_indicator_values_and_optional_cause():
    status = Measurement.model_fields["status"].annotation
    assert set(get_args(status)) == {"measured", "in_progress", "unavailable"}
    assert Measurement(status="measured").cause is None


def test_unknown_participant_error_is_the_participants_error():
    assert gateways.ParticipantNotFound.__name__ == "ParticipantNotFound"
