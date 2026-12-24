"""Request and response schemas of the researcher HTTP API."""

from datetime import datetime
from typing import Annotated, Any

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    ValidationInfo,
    field_validator,
)
from pydantic_core import PydanticCustomError

from app.core.ids import EntityId
from app.modules.experiments.task_types import (
    DESCRIPTION_MAX,
    INSTRUCTIONS_MAX,
    NAME_MAX,
    PLAIN_TEXT,
    SCENARIO_MAX,
    TASK_TYPES,
    PlainTextContent,
)


def clean_name(value: str) -> str:
    """Trim the name, then reject a blank or over-long one with a stable error type."""
    value = value.strip()
    if not value:
        raise PydanticCustomError("blank_name", "Name must not be blank")
    if len(value) > NAME_MAX:
        raise PydanticCustomError("string_too_long", "Name is too long")
    return value


CleanName = Annotated[str, AfterValidator(clean_name)]


class _Request(BaseModel):
    # Unknown keys are rejected so a hidden or tracking field cannot be sent.
    model_config = ConfigDict(extra="forbid")


def _hide_null_from_schema(schema: dict[str, Any]) -> None:
    """Publish patch fields as non-nullable, matching the runtime null rejection.

    The Python type stays `X | None` because None is the internal "omitted" default.
    """
    for prop in schema.get("properties", {}).values():
        prop.pop("default", None)
        branches = prop.pop("anyOf", None)
        if branches is not None:
            (kept,) = [b for b in branches if b.get("type") != "null"]
            prop.update(kept)


class _PatchRequest(_Request):
    """An omitted key means "unchanged"; an explicit null is never a value."""

    model_config = ConfigDict(extra="forbid", json_schema_extra=_hide_null_from_schema)

    @field_validator("*", mode="before")
    @classmethod
    def _no_null_value(cls, value: object, info: ValidationInfo) -> object:
        if value is None:
            code = "blank_name" if info.field_name == "name" else "missing"
            raise PydanticCustomError(code, "Value required")
        return value


class ExperimentCreate(_Request):
    name: CleanName


class ExperimentRename(_Request):
    name: CleanName


class TaskCreate(_Request):
    name: CleanName
    description: str = Field("", max_length=DESCRIPTION_MAX)
    task_type: str = PLAIN_TEXT

    @field_validator("task_type")
    @classmethod
    def _task_type(cls, value: str) -> str:
        if value not in TASK_TYPES:
            raise PydanticCustomError("unknown_task_type", "Unknown task type")
        return value


class TaskUpdate(_PatchRequest):
    # `task_type` is deliberately absent: extra="forbid" rejects an attempt to change it.
    name: CleanName | None = None
    description: str | None = Field(None, max_length=DESCRIPTION_MAX)


class VariantCreate(_Request):
    name: CleanName
    instructions: str = Field("", max_length=INSTRUCTIONS_MAX)
    scenario: str = Field("", max_length=SCENARIO_MAX)
    content: PlainTextContent = Field(default_factory=PlainTextContent)


class VariantUpdate(_PatchRequest):
    name: CleanName | None = None
    instructions: str | None = Field(None, max_length=INSTRUCTIONS_MAX)
    scenario: str | None = Field(None, max_length=SCENARIO_MAX)
    content: PlainTextContent | None = None


class ExperimentSummary(BaseModel):
    id: EntityId
    name: str
    frozen: bool
    updated_at: datetime


class ConditionOut(BaseModel):
    id: EntityId
    key: str
    display_name: str
    ai_access_allowed: bool


class VariantOut(BaseModel):
    id: EntityId
    task_id: EntityId
    name: str
    instructions: str
    scenario: str
    content: PlainTextContent
    missing_fields: list[str]
    version: int
    updated_at: datetime


class TaskOut(BaseModel):
    id: EntityId
    experiment_id: EntityId
    name: str
    description: str
    task_type: str
    version: int
    updated_at: datetime


class TaskWithVariants(TaskOut):
    variants: list[VariantOut]


class PathCreate(_Request):
    name: CleanName


class ActivityIn(_Request):
    # A missing `activity_id` is a new activity. A null selection is a draft activity.
    activity_id: EntityId | None = None
    task_variant_id: EntityId | None = None
    condition_id: EntityId | None = None


class PathSave(_Request):
    name: CleanName
    activities: list[ActivityIn]


class ActivityOut(BaseModel):
    activity_id: EntityId
    position: int
    task_variant_id: EntityId | None
    condition_id: EntityId | None


class PathIssueOut(BaseModel):
    code: str
    activity_id: EntityId | None = None
    position: int | None = None


class PathOut(BaseModel):
    id: EntityId
    experiment_id: EntityId
    name: str
    version: int
    updated_at: datetime
    activities: list[ActivityOut]
    assignable: bool
    issues: list[PathIssueOut]


class PathSummary(BaseModel):
    path_count: int
    assignable_path_count: int


class ExperimentDetail(ExperimentSummary):
    conditions: list[ConditionOut]
    tasks: list[TaskWithVariants]
    paths: list[PathOut]
    summary: PathSummary


class AssignmentPathPreview(BaseModel):
    path_id: EntityId
    path_name: str
    assignable: bool
    issues: list[PathIssueOut]


class AssignmentPreview(BaseModel):
    """Cross-module DTO: every field describes one accepted snapshot of the experiment."""

    experiment_id: EntityId
    frozen: bool
    confirmation: str
    paths: list[AssignmentPathPreview]


class AssignabilityResult(BaseModel):
    """Exactly one of experiment_id (assignable) or
    reason_code (not assignable)."""

    assignable: bool
    experiment_id: EntityId | None = None
    reason_code: str | None = None


class AssignmentCommitResult(BaseModel):
    experiment_id: EntityId
    definition_ref: EntityId


class PathActivityOut(BaseModel):
    """Cross-module DTO: one activity of a path under a definition reference."""

    activity_id: EntityId
    position: int
    task_id: EntityId
    task_variant_id: EntityId
    condition_id: EntityId
    ai_access_allowed: bool


class ExecutionPathOut(BaseModel):
    """Cross-module DTO: activities are ordered by ascending `position`."""

    experiment_id: EntityId
    activities: list[PathActivityOut]


class TaskVariantContentOut(BaseModel):
    """Cross-module DTO: variant content as stored. It carries no description, condition,
    answer type, time limit or model setting."""

    instructions: str
    scenario: str | None = None
    content: PlainTextContent


class DefinitionLabelsOut(BaseModel):
    """Cross-module DTO: display names keyed by id only."""

    labels: dict[EntityId, str]
