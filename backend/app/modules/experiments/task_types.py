"""Registry of task types: the content model and the completeness rule of each type.

Batch 2 registers `plain_text` only. A new type adds one entry and needs no migration,
because `tasks.task_type` is plain text validated here.
"""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

# Proposed limits (design U-15), confirmed in peer review. Length counts code points.
NAME_MAX = 120
DESCRIPTION_MAX = 2_000
INSTRUCTIONS_MAX = 10_000
SCENARIO_MAX = 5_000
SOURCE_MAX = 20_000

PLAIN_TEXT = "plain_text"


class PlainTextContent(BaseModel):
    model_config = ConfigDict(extra="forbid")

    task_type: Literal["plain_text"] = "plain_text"
    schema_version: Literal[1] = 1
    source_materials: str | None = Field(None, max_length=SOURCE_MAX)


@dataclass(frozen=True)
class TaskTypeSpec:
    key: str
    content_model: type[BaseModel]
    # Arguments: instructions, scenario, content. Returns stable keys of missing fields.
    missing_fields: Callable[[str, str | None, BaseModel], list[str]]


def _plain_text_missing(instructions: str, scenario: str | None, content: BaseModel) -> list[str]:
    return [] if instructions.strip() else ["instructions"]


TASK_TYPES: dict[str, TaskTypeSpec] = {
    PLAIN_TEXT: TaskTypeSpec(PLAIN_TEXT, PlainTextContent, _plain_text_missing),
}
