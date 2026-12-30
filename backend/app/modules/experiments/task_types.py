"""Registry of task types: the content model and the completeness rule of each type.

Batch 2 registers `plain_text`, Batch 9 adds `mobile_plan`. A new type adds one entry and needs
no migration, because `tasks.task_type` is plain text validated here.
"""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Annotated, Any, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, Discriminator, Field, Tag
from pydantic_core import PydanticCustomError

# Proposed limits (design U-15), confirmed in peer review. Length counts code points.
NAME_MAX = 120
DESCRIPTION_MAX = 2_000
INSTRUCTIONS_MAX = 10_000
SCENARIO_MAX = 5_000
SOURCE_MAX = 20_000
SHORT_MAX = 120
MARKETING_MAX = 1_000
TAB_MAX = 5_000
COUNTRIES_MAX = 300
COUNTRY_NAME_MAX = 100

PLAIN_TEXT = "plain_text"
MOBILE_PLAN = "mobile_plan"


class PlainTextContent(BaseModel):
    model_config = ConfigDict(extra="forbid")

    task_type: Literal["plain_text"] = "plain_text"
    schema_version: Literal[1] = 1
    source_materials: str | None = Field(None, max_length=SOURCE_MAX)


def _country_not_blank(value: str) -> str:
    # The text is kept exactly as entered; only an empty or whitespace-only entry is refused.
    if not value.strip():
        raise PydanticCustomError("blank_country", "Country name must not be blank")
    return value


CountryName = Annotated[str, Field(max_length=COUNTRY_NAME_MAX), AfterValidator(_country_not_blank)]


class MobilePlanTabs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    plan_details: str = Field("", max_length=TAB_MAX)
    domestic_browsing: str = Field("", max_length=TAB_MAX)
    clarifications: str = Field("", max_length=TAB_MAX)
    countries: list[CountryName] = Field(default_factory=list, max_length=COUNTRIES_MAX)


class MobilePlanOffer(BaseModel):
    model_config = ConfigDict(extra="forbid")

    company: str = Field("", max_length=SHORT_MAX)
    plan_name: str = Field("", max_length=SHORT_MAX)
    advertised_price: str = Field("", max_length=SHORT_MAX)
    data_allowance: str = Field("", max_length=SHORT_MAX)
    marketing_text: str = Field("", max_length=MARKETING_MAX)
    tabs: MobilePlanTabs = Field(default_factory=MobilePlanTabs)


class MobilePlanContent(BaseModel):
    model_config = ConfigDict(extra="forbid")

    task_type: Literal["mobile_plan"] = "mobile_plan"
    schema_version: Literal[1] = 1
    offers: list[MobilePlanOffer] = Field(min_length=2, max_length=2)


def _content_tag(value: Any) -> str | None:
    # Content without a `task_type` is `plain_text`, as before the union existed.
    if isinstance(value, dict):
        return value.get("task_type", PLAIN_TEXT)
    return getattr(value, "task_type", None)


TaskContent = Annotated[
    Annotated[PlainTextContent, Tag(PLAIN_TEXT)] | Annotated[MobilePlanContent, Tag(MOBILE_PLAN)],
    Discriminator(_content_tag),
]


@dataclass(frozen=True)
class TaskTypeSpec:
    key: str
    content_model: type[BaseModel]
    # Arguments: instructions, scenario, content. Returns stable keys of missing fields.
    missing_fields: Callable[[str, str | None, BaseModel], list[str]]


def _plain_text_missing(instructions: str, scenario: str | None, content: BaseModel) -> list[str]:
    return [] if instructions.strip() else ["instructions"]


_OFFER_REQUIRED = ("company", "plan_name", "advertised_price", "data_allowance")


def _mobile_plan_missing(instructions: str, scenario: str | None, content: BaseModel) -> list[str]:
    """Stable keys of the required fields that are blank (design U-6). Whitespace is blank."""
    assert isinstance(content, MobilePlanContent)
    missing = [
        key
        for key, value in (("instructions", instructions), ("scenario", scenario))
        if not (value or "").strip()
    ]
    for index, offer in enumerate(content.offers):
        missing += [
            f"offers.{index}.{name}" for name in _OFFER_REQUIRED if not getattr(offer, name).strip()
        ]
        if not offer.tabs.plan_details.strip():
            missing.append(f"offers.{index}.tabs.plan_details")
    return missing


TASK_TYPES: dict[str, TaskTypeSpec] = {
    PLAIN_TEXT: TaskTypeSpec(PLAIN_TEXT, PlainTextContent, _plain_text_missing),
    MOBILE_PLAN: TaskTypeSpec(MOBILE_PLAN, MobilePlanContent, _mobile_plan_missing),
}
