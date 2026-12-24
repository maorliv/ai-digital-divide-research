"""Participant HTTP routes of the runtime module (design, Participant HTTP API; sync endpoints)."""

import importlib
from http import HTTPStatus
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.clock import Clock, get_clock
from app.core.database import get_session
from app.core.ids import EntityId
from app.core.routing import API_PREFIX
from app.modules.runtime.gateways import (
    ExperimentsGateway,
    InvalidCredential,
    NoAssignment,
    ParticipantsGateway,
    UnknownParticipantCode,
)
from app.modules.runtime.schemas import EntryRequest, EntryResponse, SessionState
from app.modules.runtime.service import RuntimeService

UNKNOWN_CODE = "unknown_code"
NO_PATH_ASSIGNED = "no_path_assigned"
INVALID_CREDENTIAL = "invalid_credential"


def get_participants_gateway() -> ParticipantsGateway:
    # Resolved at call time; the provider functions are wired in at the Minimum V1
    # integration checkpoint (design, Injected collaborators).
    return importlib.import_module("app.modules.participants.service")  # type: ignore[return-value]


def get_experiments_gateway() -> ExperimentsGateway:
    return importlib.import_module("app.modules.experiments.service")  # type: ignore[return-value]


DbSession = Annotated[Session, Depends(get_session)]
ClockDep = Annotated[Clock, Depends(get_clock)]
ParticipantsDep = Annotated[ParticipantsGateway, Depends(get_participants_gateway)]
ExperimentsDep = Annotated[ExperimentsGateway, Depends(get_experiments_gateway)]

# auto_error=False: a missing or non-bearer header is denied with the same code as an
# unrecognized credential.
_bearer = HTTPBearer(auto_error=False)


def _error(status: HTTPStatus, code: str) -> HTTPException:
    headers = {"WWW-Authenticate": "Bearer"} if status == HTTPStatus.UNAUTHORIZED else None
    return HTTPException(status_code=status, detail={"code": code}, headers=headers)


def identified_participant(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
    participants: ParticipantsDep,
) -> EntityId:
    """Identify every protected request before anything else (Requirement 1.8).

    The credential is passed on as received and is never parsed, stored or logged.
    """
    if credentials is None:
        raise _error(HTTPStatus.UNAUTHORIZED, INVALID_CREDENTIAL)
    try:
        return participants.identify_participant(credentials.credentials)
    except InvalidCredential:
        raise _error(HTTPStatus.UNAUTHORIZED, INVALID_CREDENTIAL) from None


ParticipantId = Annotated[EntityId, Depends(identified_participant)]


def get_runtime_service(
    db: DbSession, clock: ClockDep, participants: ParticipantsDep, experiments: ExperimentsDep
) -> RuntimeService:
    return RuntimeService(db, clock, participants, experiments)


ServiceDep = Annotated[RuntimeService, Depends(get_runtime_service)]

router = APIRouter(prefix=f"{API_PREFIX}/runtime", tags=["runtime"])
# Every route on this router is protected by identification.
protected_router = APIRouter(dependencies=[Depends(identified_participant)])


@router.post("/entry", response_model=EntryResponse)
def enter(body: EntryRequest, service: ServiceDep) -> EntryResponse:
    try:
        return service.enter(body.participant_code)
    except UnknownParticipantCode:
        raise _error(HTTPStatus.NOT_FOUND, UNKNOWN_CODE) from None
    except NoAssignment:
        raise _error(HTTPStatus.CONFLICT, NO_PATH_ASSIGNED) from None


@protected_router.get("/session", response_model=SessionState)
def get_session_state(participant_id: ParticipantId, service: ServiceDep) -> SessionState:
    return service.session_state(participant_id)


router.include_router(protected_router)
