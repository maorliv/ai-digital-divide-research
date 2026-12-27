"""Domain exceptions of the participants module and their single HTTP mapping.

Validation errors use the standard FastAPI 422 list shape. Every other researcher-route error is
`{"detail": {"code": <CODE>}}`. Exceptions carry ids and codes only, never researcher-entered
text or participant codes.
"""

import logging
from dataclasses import dataclass
from http import HTTPStatus

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.modules.experiments import errors as experiments_errors

logger = logging.getLogger(__name__)


class ParticipantsError(Exception):
    """Base class of every domain exception raised by the participants module."""


class ParticipantNotFound(ParticipantsError):
    pass


class AssignmentLocked(ParticipantsError):
    """Reassignment or unassignment after the participant's lock."""


class AssignmentChanged(ParticipantsError):
    """`expected_path_id` differs from the stored path and the requested state does not hold."""


class AssignmentNotSaved(ParticipantsError):
    """Confirmed rollback of an assignment write. Nothing was written by this attempt."""


class AssignmentNotConfirmed(ParticipantsError):
    """The commit was lost or unanswered, so the outcome is unknown."""


class RequestIdMismatch(ParticipantsError):
    """A creation request reuses an identifier of this experiment with another requested path."""


class CreationNotSaved(ParticipantsError):
    """Confirmed rollback of the creation transaction. Nothing was stored."""


class CreationNotConfirmed(ParticipantsError):
    """The creation commit was lost or unanswered. No record or code may be asserted."""


class UnknownParticipantCode(Exception):
    """No participant has this code, or the code is malformed. It never says which."""


class NoAssignment(Exception):
    """The participant exists and has no assigned path. Not a researcher error."""


class LockNotSaved(Exception):
    """Confirmed rollback of the lock transaction. Nothing was stored by this attempt."""


class LockNotConfirmed(Exception):
    """The lock commit was lost or unanswered. No values are returned; a retry is idempotent."""


class InvalidCredential(Exception):
    """The credential is not valid. It never says which check failed. Not a researcher error."""


@dataclass(frozen=True)
class HttpMapping:
    status: HTTPStatus
    code: str


PARTICIPANT_NOT_FOUND = "PARTICIPANT_NOT_FOUND"
ASSIGNMENT_LOCKED = "ASSIGNMENT_LOCKED"
ASSIGNMENT_CHANGED = "ASSIGNMENT_CHANGED"
ASSIGNMENT_NOT_SAVED = "ASSIGNMENT_NOT_SAVED"
ASSIGNMENT_NOT_CONFIRMED = "ASSIGNMENT_NOT_CONFIRMED"
REQUEST_ID_MISMATCH = "REQUEST_ID_MISMATCH"
CREATION_NOT_SAVED = "CREATION_NOT_SAVED"
CREATION_NOT_CONFIRMED = "CREATION_NOT_CONFIRMED"
PATH_NOT_ASSIGNABLE = "PATH_NOT_ASSIGNABLE"
PATH_NOT_IN_EXPERIMENT = "PATH_NOT_IN_EXPERIMENT"
CONFIRMATION_REQUIRED = "CONFIRMATION_REQUIRED"
CONFIRMATION_STALE = "CONFIRMATION_STALE"

# One row per participants exception class.
HTTP_MAPPING: dict[type[ParticipantsError], HttpMapping] = {
    ParticipantNotFound: HttpMapping(HTTPStatus.NOT_FOUND, PARTICIPANT_NOT_FOUND),
    AssignmentLocked: HttpMapping(HTTPStatus.CONFLICT, ASSIGNMENT_LOCKED),
    AssignmentChanged: HttpMapping(HTTPStatus.CONFLICT, ASSIGNMENT_CHANGED),
    AssignmentNotSaved: HttpMapping(HTTPStatus.INTERNAL_SERVER_ERROR, ASSIGNMENT_NOT_SAVED),
    AssignmentNotConfirmed: HttpMapping(HTTPStatus.SERVICE_UNAVAILABLE, ASSIGNMENT_NOT_CONFIRMED),
    RequestIdMismatch: HttpMapping(HTTPStatus.CONFLICT, REQUEST_ID_MISMATCH),
    CreationNotSaved: HttpMapping(HTTPStatus.INTERNAL_SERVER_ERROR, CREATION_NOT_SAVED),
    CreationNotConfirmed: HttpMapping(HTTPStatus.SERVICE_UNAVAILABLE, CREATION_NOT_CONFIRMED),
}

# Experiments exceptions that the Experiments module leaves unmapped and that this module
# relays to the researcher. The others (busy, not found) are mapped by Experiments itself.
RELAYED_MAPPING: dict[type[experiments_errors.ExperimentsError], HttpMapping] = {
    experiments_errors.PathNotAssignable: HttpMapping(HTTPStatus.CONFLICT, PATH_NOT_ASSIGNABLE),
    experiments_errors.ConfirmationRequired: HttpMapping(
        HTTPStatus.CONFLICT, CONFIRMATION_REQUIRED
    ),
    experiments_errors.ConfirmationStale: HttpMapping(HTTPStatus.CONFLICT, CONFIRMATION_STALE),
    experiments_errors.PathNotInExperiment: HttpMapping(
        HTTPStatus.UNPROCESSABLE_ENTITY, PATH_NOT_IN_EXPERIMENT
    ),
}


def refusal_code(error: Exception) -> str | None:
    """The stable code of an assignment failure, for the `refused` outcome of a combined creation.

    None when the exception has no code, so the caller propagates it instead of inventing one.
    """
    mapping = HTTP_MAPPING.get(type(error)) or RELAYED_MAPPING.get(type(error))
    if mapping is None:
        experiments_mapping = experiments_errors.HTTP_MAPPING.get(type(error))
        return experiments_mapping.code if experiments_mapping is not None else None
    return mapping.code


def _make_handler(mapping: HttpMapping):
    async def handler(request: Request, exc: Exception) -> JSONResponse:
        detail: dict[str, str] = {"code": mapping.code}
        if isinstance(exc, experiments_errors.PathNotAssignable):
            # The single reason code of Spec 01; the interface refetches the preview.
            detail["reason_code"] = exc.reason
        # The outcome vocabulary of a write: a confirmed rollback is refused, a lost commit is
        # unknown. The unknown body never says "not saved" or "unassigned".
        if isinstance(exc, AssignmentNotSaved):
            detail["outcome"] = "refused"
        elif isinstance(exc, AssignmentNotConfirmed):
            detail["outcome"] = "unknown"
        logger.info("participants error: %s", mapping.code)
        return JSONResponse(status_code=mapping.status, content={"detail": detail})

    return handler


def register_participants_error_handlers(app: FastAPI) -> None:
    for exc_class, mapping in {**HTTP_MAPPING, **RELAYED_MAPPING}.items():
        app.add_exception_handler(exc_class, _make_handler(mapping))
