"""Request and response schemas of the researcher participants API."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.core.ids import EntityId


class PreviewIssueOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    reason_code: str
    activity_id: EntityId | None = None
    position: int | None = None


class PreviewPathOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    path_id: EntityId
    path_name: str
    assignable: bool
    issues: list[PreviewIssueOut]


class AssignmentPreviewOut(BaseModel):
    """The Experiments preview relayed unchanged. `confirmation` is opaque and never stored."""

    model_config = ConfigDict(from_attributes=True)

    experiment_id: EntityId
    frozen: bool
    confirmation: str
    paths: list[PreviewPathOut]


class AssignmentRequest(BaseModel):
    """`expected_path_id` has three states: omitted, explicit null, or a path identifier.

    Presence is read from `model_fields_set`, never from the value, because the default `None`
    would make an omitted field and an explicit null indistinguishable.
    """

    model_config = ConfigDict(extra="forbid")

    path_id: EntityId
    expected_path_id: EntityId | None = None
    # Opaque token of the Experiments preview; passed back unchanged and never stored.
    confirmation: str | None = Field(default=None, min_length=1, max_length=512)


class UnassignRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    expected_path_id: EntityId | None = None


class ParticipantStateOut(BaseModel):
    """What is stored now. It is an observation and does not show which request wrote it."""

    model_config = ConfigDict(from_attributes=True)

    participant_id: EntityId
    code: str
    status: Literal["unassigned", "assigned", "locked"]
    assigned_path_id: EntityId | None
    created_at: datetime
    assigned_at: datetime | None


class AssignmentWriteOut(BaseModel):
    outcome: Literal["assigned", "unassigned"]
    observed_state: ParticipantStateOut


class ParticipantOverviewOut(BaseModel):
    """The roster and per-path facts of one experiment. Carries no confirmation."""

    experiment_id: EntityId
    frozen: bool
    paths: list[PreviewPathOut]
    participants: list[ParticipantStateOut]
