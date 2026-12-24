"""Runtime DTOs: the provided cross-module results and the participant API bodies.

Cross-module results follow `runtime-activity-context.md` and `runtime-results-access.md`. The
participant API shapes are provisional (design, Participant HTTP API); OpenAPI becomes
authoritative for them once the routes exist.
"""

from typing import Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict

from app.core.ids import EntityIdField
from app.modules.runtime.gateways import TaskContent

ActivityState = Literal[
    "not_started", "in_progress", "completed", "timed_out", "incomplete", "failed"
]
# Results carry no `not_started` rows (runtime-results-access.md, Decisions).
StartedActivityState = Literal["in_progress", "completed", "timed_out", "incomplete", "failed"]
SessionStage = Literal["ready_to_start", "in_progress", "finished", "blocked"]


class _Dto(BaseModel):
    model_config = ConfigDict(frozen=True)


class _Request(BaseModel):
    model_config = ConfigDict(extra="forbid")


# Cross-module results


class ActivityContext(_Dto):
    ai_access_allowed: bool
    activity_active: bool


class SubmissionRecord(_Dto):
    experiment_id: EntityIdField
    path_id: EntityIdField
    definition_ref: EntityIdField
    task_variant_id: EntityIdField
    condition_id: EntityIdField
    participant_id: EntityIdField
    activity_id: EntityIdField
    submission_id: EntityIdField
    submitted_at: AwareDatetime
    duration_ms: int
    raw_output: str


class Measurement(_Dto):
    status: Literal["measured", "in_progress", "unavailable"]
    cause: str | None = None


class ProgressActivity(_Dto):
    activity_id: EntityIdField
    position: int
    experiment_id: EntityIdField
    path_id: EntityIdField
    definition_ref: EntityIdField
    task_variant_id: EntityIdField
    condition_id: EntityIdField
    state: StartedActivityState
    started_at: AwareDatetime
    ended_at: AwareDatetime | None = None
    duration_ms: int | None = None
    measurement: Measurement
    partial_output: str | None = None


class Progress(_Dto):
    participant_id: EntityIdField
    activities: tuple[ProgressActivity, ...]
    # Present only after the session finished. `pre_start_failures` is absent because V1
    # records no failure before an activity starts.
    session_finished_at: AwareDatetime | None = None


# Participant API


class EntryRequest(_Request):
    participant_code: str


class SessionState(_Dto):
    stage: SessionStage
    current_activity_id: EntityIdField | None = None
    position: int | None = None
    total: int | None = None
    activity_state: ActivityState | None = None


class EntryResponse(_Dto):
    credential: str
    session: SessionState


class StartRequest(_Request):
    expected_activity_id: EntityIdField | None = None


class ActivityPayload(_Dto):
    activity_id: EntityIdField
    position: int
    total: int
    instructions: str
    scenario: str | None = None
    content: TaskContent
    # Carried only when the release scope is Full V1.
    ai_access_allowed: bool | None = None


class SubmissionRequest(_Request):
    raw_output: str


class SubmissionConfirmation(_Dto):
    submission_id: EntityIdField
    activity_id: EntityIdField
