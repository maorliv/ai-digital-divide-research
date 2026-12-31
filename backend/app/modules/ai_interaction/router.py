"""Participant HTTP routes of the ai_interaction module (design, Participant HTTP API).

`main.py` includes this router only in Full V1 (design C2, JD-4).
"""

from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.clock import Clock, get_clock
from app.core.config import get_settings
from app.core.database import get_session
from app.core.ids import EntityId
from app.core.routing import API_PREFIX
from app.modules.ai_interaction.authorization import ActivityAuthorizer, AuthorizedActivity
from app.modules.ai_interaction.errors import FailClosedRoute
from app.modules.ai_interaction.gateways import ParticipantsGateway, RuntimeGateway
from app.modules.ai_interaction.mock_source import MockResponseSource, ScriptedMockSource
from app.modules.ai_interaction.repository import ChatTurn, StoredMessage
from app.modules.ai_interaction.schemas import (
    ChatHistoryResponse,
    ChatTurnResponse,
    InteractionMessage,
    SendMessageRequest,
)
from app.modules.ai_interaction.service import ChatService

MESSAGES = "/activities/{activity_id}/messages"


def get_participants_gateway() -> ParticipantsGateway:
    return ParticipantsGateway()


def get_runtime_gateway() -> RuntimeGateway:
    return RuntimeGateway()


def get_mock_source() -> MockResponseSource:
    return ScriptedMockSource(delay_ms=get_settings().mock_response_delay_ms)


ClockDep = Annotated[Clock, Depends(get_clock)]


def capture_received_at(clock: ClockDep) -> datetime:
    """The receipt time of the participant message (LD-3). Declared first on the send route, so
    it is read before identification or any other work."""
    return clock.now()


ReceivedAt = Annotated[datetime, Depends(capture_received_at)]

# auto_error=False: a missing or non-bearer header is a Refusal with the module's own code.
_bearer = HTTPBearer(auto_error=False)


def authorized_activity(
    activity_id: EntityId,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
    db: Annotated[Session, Depends(get_session)],
    participants: Annotated[ParticipantsGateway, Depends(get_participants_gateway)],
    runtime: Annotated[RuntimeGateway, Depends(get_runtime_gateway)],
) -> AuthorizedActivity:
    """Runs on every request, a retry included, before the body is validated (LD-5, 9.2).

    FastAPI resolves route dependencies before body fields, so a Refusal wins over a body
    validation error (I-3). The credential is passed on as received and never logged. `db` is
    the request's one session, the same one the chat service receives.
    """
    credential = credentials.credentials if credentials is not None else None
    return ActivityAuthorizer(participants, runtime).authorize(db, credential, activity_id)


Authorized = Annotated[AuthorizedActivity, Depends(authorized_activity)]


def get_chat_service(
    db: Annotated[Session, Depends(get_session)],
    clock: ClockDep,
    source: Annotated[MockResponseSource, Depends(get_mock_source)],
) -> ChatService:
    return ChatService(db, clock, source, get_settings().chat_lock_timeout_ms)


router = APIRouter(
    prefix=f"{API_PREFIX}/ai-interaction", tags=["ai-interaction"], route_class=FailClosedRoute
)


def _view(message: StoredMessage) -> InteractionMessage:
    return InteractionMessage(
        interaction_id=message.interaction_id,
        sequence=message.sequence,
        sender=message.sender,
        content=message.content,
        created_at=message.created_at,
    )


def _response(turn: ChatTurn) -> ChatTurnResponse:
    return ChatTurnResponse(
        participant_message=_view(turn.participant), assistant_message=_view(turn.assistant)
    )


@router.post(MESSAGES)
def send_message(
    received_at: ReceivedAt,
    auth: Authorized,
    body: SendMessageRequest,
    service: Annotated[ChatService, Depends(get_chat_service)],
) -> ChatTurnResponse:
    """A new turn and a replay look the same (200). The response is built from what was
    committed, so it is sent only after both records are durable (4.4, 7.7)."""
    return _response(service.send_message(auth, body, received_at))


@router.get(MESSAGES)
def get_history(
    auth: Authorized, service: Annotated[ChatService, Depends(get_chat_service)]
) -> ChatHistoryResponse:
    """Only the identified participant's conversation in the authorized activity (6.1 to 6.5).
    Creates no record. A failed read is a 503, never an empty list."""
    return ChatHistoryResponse(messages=[_view(m) for m in service.get_history(auth)])
