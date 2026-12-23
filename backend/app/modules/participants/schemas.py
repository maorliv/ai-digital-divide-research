"""Request and response schemas of the researcher participants API."""

from pydantic import BaseModel, ConfigDict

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
