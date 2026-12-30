"""Participant HTTP request and response shapes (design, Participant HTTP API, Validation) and
the DTO of the interface provided to `monitoring`."""

from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import AfterValidator, BaseModel, ConfigDict, Field
from pydantic_core import PydanticCustomError

# Enforced by the application only, so a longer reply from a later model needs no migration (C1).
MAX_CONTENT_LENGTH = 10_000


def _not_blank(value: str) -> str:
    # str.strip() also removes Unicode whitespace (5.1). The value itself is returned
    # unchanged: the stored text is never trimmed or normalized (7.2).
    if not value.strip():
        raise PydanticCustomError("blank_content", "Content is blank")
    return value


MessageContent = Annotated[str, Field(max_length=MAX_CONTENT_LENGTH), AfterValidator(_not_blank)]


class SendMessageRequest(BaseModel):
    # A client-supplied participant_id, permission or state is an unknown field (2.2, 3.2).
    model_config = ConfigDict(extra="forbid")

    request_key: UUID
    content: MessageContent


class InteractionMessage(BaseModel):
    """Participant-facing view of one record. No participant id and no request key."""

    interaction_id: UUID
    sequence: int
    sender: Literal["participant", "assistant"]
    content: str
    created_at: datetime


class ChatTurnResponse(BaseModel):
    participant_message: InteractionMessage
    assistant_message: InteractionMessage


class ChatHistoryResponse(BaseModel):
    messages: list[InteractionMessage]  # ordered by sequence; an empty list is valid


class InteractionRecordDto(BaseModel):
    """One record as `monitoring` reads it (`ai-interaction-records-access.md`). Never an ORM
    object, and no request key."""

    model_config = ConfigDict(frozen=True)

    interaction_id: UUID
    participant_id: UUID
    activity_id: UUID
    sequence: int
    sender: Literal["participant", "assistant"]
    content: str
    created_at: datetime
