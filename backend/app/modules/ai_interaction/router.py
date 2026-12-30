"""Participant HTTP routes of the ai_interaction module (design, Participant HTTP API).

`main.py` includes this router only in Full V1 (design C2, JD-4).
"""

from http import HTTPStatus
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.config import get_settings
from app.core.ids import EntityId
from app.core.routing import API_PREFIX
from app.modules.ai_interaction.authorization import ActivityAuthorizer, AuthorizedActivity
from app.modules.ai_interaction.errors import FailClosedRoute
from app.modules.ai_interaction.gateways import ParticipantsGateway, RuntimeGateway
from app.modules.ai_interaction.mock_source import MockResponseSource, ScriptedMockSource
from app.modules.ai_interaction.schemas import SendMessageRequest

MESSAGES = "/activities/{activity_id}/messages"


def get_participants_gateway() -> ParticipantsGateway:
    return ParticipantsGateway()


def get_runtime_gateway() -> RuntimeGateway:
    return RuntimeGateway()


def get_mock_source() -> MockResponseSource:
    return ScriptedMockSource(delay_ms=get_settings().mock_response_delay_ms)


# auto_error=False: a missing or non-bearer header is a Refusal with the module's own code.
_bearer = HTTPBearer(auto_error=False)


def authorized_activity(
    activity_id: EntityId,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
    participants: Annotated[ParticipantsGateway, Depends(get_participants_gateway)],
    runtime: Annotated[RuntimeGateway, Depends(get_runtime_gateway)],
) -> AuthorizedActivity:
    """Runs on every request before the body is validated (LD-5).

    FastAPI resolves route dependencies before body fields, so a Refusal wins over a body
    validation error (I-3). The credential is passed on as received and never logged.
    """
    credential = credentials.credentials if credentials is not None else None
    return ActivityAuthorizer(participants, runtime).authorize(credential, activity_id)


Authorized = Annotated[AuthorizedActivity, Depends(authorized_activity)]

router = APIRouter(
    prefix=f"{API_PREFIX}/ai-interaction", tags=["ai-interaction"], route_class=FailClosedRoute
)


# The chat turn (Batch 3) and the history (Batch 4) are not implemented yet, so an
# authorized request still fails closed and serves nothing.
@router.post(MESSAGES)
def send_message(auth: Authorized, body: SendMessageRequest) -> None:
    raise HTTPException(status_code=HTTPStatus.NOT_IMPLEMENTED)


@router.get(MESSAGES)
def get_history(auth: Authorized) -> None:
    raise HTTPException(status_code=HTTPStatus.NOT_IMPLEMENTED)
