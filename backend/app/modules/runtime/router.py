"""Participant HTTP routes of the runtime module (design, Participant HTTP API; sync endpoints)."""

import importlib
from datetime import datetime
from http import HTTPStatus
from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.clock import Clock, get_clock
from app.core.config import get_settings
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
from app.modules.runtime.schemas import (
    ActivityPayload,
    EntryRequest,
    EntryResponse,
    SessionState,
    StartRequest,
    SubmissionConfirmation,
    SubmissionRequest,
)
from app.modules.runtime.service import (
    ActivityChanged,
    ActivityClosed,
    ActivityNotOnPath,
    AlreadySubmitted,
    ContentUnavailable,
    IdempotencyKeyReuse,
    RuntimeService,
    StartUnavailable,
    SubmissionNotConfirmed,
    SubmissionOutcomeUnknown,
)

UNKNOWN_CODE = "unknown_code"
NO_PATH_ASSIGNED = "no_path_assigned"
INVALID_CREDENTIAL = "invalid_credential"
ACTIVITY_NOT_ON_PATH = "activity_not_on_path"
ACTIVITY_CHANGED = "activity_changed"
ALREADY_SUBMITTED = "already_submitted"
IDEMPOTENCY_KEY_REUSE = "idempotency_key_reuse"
SESSION_UNAVAILABLE = "session_unavailable"
CONTENT_UNAVAILABLE = "content_unavailable"
SUBMISSION_OUTCOME_UNKNOWN = "submission_outcome_unknown"
SUBMISSION_NOT_CONFIRMED = "submission_not_confirmed"
ACTIVITY_CLOSED = "activity_closed"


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


def capture_received_at(clock: ClockDep) -> datetime:
    """The submit end-boundary candidate, taken before identification or any other work
    (design, Submit sequence step 1). Resolved first on the protected router; the cache
    gives the submit route the same value."""
    return clock.now()


ReceivedAt = Annotated[datetime, Depends(capture_received_at)]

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


def get_release_scope() -> str:
    return get_settings().release_scope


ReleaseScopeDep = Annotated[str, Depends(get_release_scope)]


def get_runtime_service(
    db: DbSession,
    clock: ClockDep,
    participants: ParticipantsDep,
    experiments: ExperimentsDep,
    release_scope: ReleaseScopeDep,
) -> RuntimeService:
    return RuntimeService(
        db,
        clock,
        participants,
        experiments,
        release_scope,
        get_settings().submission_verification_lock_timeout_ms,
    )


ServiceDep = Annotated[RuntimeService, Depends(get_runtime_service)]

router = APIRouter(prefix=f"{API_PREFIX}/runtime", tags=["runtime"])
# Every route on this router is protected by identification.
protected_router = APIRouter(
    dependencies=[Depends(capture_received_at), Depends(identified_participant)]
)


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


@protected_router.post(
    "/activities/current/start", response_model=ActivityPayload, response_model_exclude_unset=True
)
def start_current_activity(
    body: StartRequest, participant_id: ParticipantId, service: ServiceDep
) -> ActivityPayload:
    try:
        return service.start_current(participant_id, body.expected_activity_id)
    except ActivityNotOnPath:
        raise _error(HTTPStatus.FORBIDDEN, ACTIVITY_NOT_ON_PATH) from None
    except ActivityChanged as changed:
        raise HTTPException(
            status_code=HTTPStatus.CONFLICT,
            detail={
                "code": ACTIVITY_CHANGED,
                "session": changed.session.model_dump(mode="json"),
            },
        ) from None
    except NoAssignment:
        raise _error(HTTPStatus.CONFLICT, NO_PATH_ASSIGNED) from None
    except StartUnavailable:
        raise _error(HTTPStatus.SERVICE_UNAVAILABLE, SESSION_UNAVAILABLE) from None
    except ContentUnavailable:
        raise _error(HTTPStatus.SERVICE_UNAVAILABLE, CONTENT_UNAVAILABLE) from None


@protected_router.post(
    "/activities/{activity_id}/submission", response_model=SubmissionConfirmation
)
def submit_activity(
    activity_id: EntityId,
    body: SubmissionRequest,
    received_at: ReceivedAt,
    participant_id: ParticipantId,
    service: ServiceDep,
    idempotency_key: Annotated[EntityId, Header(alias="Idempotency-Key")],
) -> SubmissionConfirmation:
    try:
        return service.submit(
            participant_id, activity_id, idempotency_key, body.raw_output, received_at
        )
    except ActivityNotOnPath:
        raise _error(HTTPStatus.FORBIDDEN, ACTIVITY_NOT_ON_PATH) from None
    except AlreadySubmitted:
        raise _error(HTTPStatus.CONFLICT, ALREADY_SUBMITTED) from None
    except IdempotencyKeyReuse:
        raise _error(HTTPStatus.CONFLICT, IDEMPOTENCY_KEY_REUSE) from None
    except SubmissionNotConfirmed:
        raise _error(HTTPStatus.SERVICE_UNAVAILABLE, SUBMISSION_NOT_CONFIRMED) from None
    except SubmissionOutcomeUnknown:
        raise _error(HTTPStatus.SERVICE_UNAVAILABLE, SUBMISSION_OUTCOME_UNKNOWN) from None
    except ActivityClosed as closed:
        # A failed retention is reported to the client and never as retained (7.13).
        raise HTTPException(
            status_code=HTTPStatus.CONFLICT,
            detail={"code": ACTIVITY_CLOSED, "output_retained": closed.output_retained},
        ) from None
    except ActivityChanged as changed:
        raise HTTPException(
            status_code=HTTPStatus.CONFLICT,
            detail={
                "code": ACTIVITY_CHANGED,
                "session": changed.session.model_dump(mode="json"),
            },
        ) from None


router.include_router(protected_router)
