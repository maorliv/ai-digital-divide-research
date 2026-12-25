"""Participant HTTP request and response shapes (design, Participant HTTP API)."""

from uuid import UUID

from pydantic import BaseModel, ConfigDict


class SendMessageRequest(BaseModel):
    # A client-supplied participant_id, permission or state is an unknown field (2.2, 3.2).
    model_config = ConfigDict(extra="forbid")

    request_key: UUID
    content: str
