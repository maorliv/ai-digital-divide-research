"""Domain exceptions of the ai_interaction module and their single HTTP mapping.

Design sections: Domain exceptions, Error Handling, Operational log entry. A Refusal, a
conflict and a technical failure answer `{"detail": {"code": <code>}}` and nothing else, so
no internal identifier, exception text or conversation content reaches the client (3.10,
8.5). Validation errors keep the standard 422 list from the application-level sanitizer
(JD-8, DG-15).
"""

import logging
from collections.abc import Callable, Coroutine
from http import HTTPStatus
from typing import Any

from fastapi import FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.routing import APIRoute
from starlette.exceptions import HTTPException

from app.core.errors import correlation_id

logger = logging.getLogger(__name__)

INVALID_CREDENTIAL = "invalid_credential"
CHAT_UNAVAILABLE = "chat_unavailable"
REQUEST_KEY_REUSE = "request_key_reuse"
TECHNICAL_FAILURE = "technical_failure"

# Log reason of an exception that no component of this module classified.
UNEXPECTED_ERROR = "unexpected_error"

TECHNICAL_FAILURE_EVENT = "ai_interaction.technical_failure"


class Refusal(Exception):
    """The request is not allowed. Becomes 401 or 403."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


class TechnicalFailure(Exception):
    """A failure outside the contract. The request fails closed. Becomes 503."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


class RequestKeyReuse(Exception):
    """A committed request key was reused with different content. Becomes 409."""


class InteractionStoreError(Exception):
    """Reading interaction records failed technically. Never an empty list."""


REFUSAL_STATUS = {
    INVALID_CREDENTIAL: HTTPStatus.UNAUTHORIZED,
    CHAT_UNAVAILABLE: HTTPStatus.FORBIDDEN,
}


def _code_response(status: HTTPStatus, code: str) -> JSONResponse:
    headers = {"WWW-Authenticate": "Bearer"} if status == HTTPStatus.UNAUTHORIZED else None
    return JSONResponse(status_code=status, content={"detail": {"code": code}}, headers=headers)


async def refusal_handler(request: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, Refusal)
    return _code_response(REFUSAL_STATUS[exc.code], exc.code)


async def request_key_reuse_handler(request: Request, exc: Exception) -> JSONResponse:
    return _code_response(HTTPStatus.CONFLICT, REQUEST_KEY_REUSE)


async def technical_failure_handler(request: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, TechnicalFailure)
    status = HTTPStatus.SERVICE_UNAVAILABLE
    # The class name only: exception text (for example SQLAlchemy's) can hold bound
    # parameters, which may be message content (15.3).
    cause = exc.__cause__
    error_class = type(cause).__name__ if cause is not None else type(exc).__name__
    logger.error(
        "%s reason=%s error_class=%s correlation_id=%s http_status=%d",
        TECHNICAL_FAILURE_EVENT,
        exc.reason,
        error_class,
        correlation_id(request),
        status,
    )
    return _code_response(status, TECHNICAL_FAILURE)


class FailClosedRoute(APIRoute):
    """The endpoint boundary of this module: an unexpected exception from a dependency or a
    handler becomes a technical failure (503) instead of the shared 500 (8.4, 8.5).

    This is not the validation sanitizer, which stays application-level (JD-8).
    """

    def get_route_handler(self) -> Callable[[Request], Coroutine[Any, Any, Response]]:
        handler = super().get_route_handler()

        async def fail_closed(request: Request) -> Response:
            try:
                return await handler(request)
            except (
                HTTPException,
                RequestValidationError,
                Refusal,
                TechnicalFailure,
                RequestKeyReuse,
            ):
                raise
            except Exception as exc:
                raise TechnicalFailure(UNEXPECTED_ERROR) from exc

        return fail_closed


def register_ai_interaction_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(Refusal, refusal_handler)
    app.add_exception_handler(RequestKeyReuse, request_key_reuse_handler)
    app.add_exception_handler(TechnicalFailure, technical_failure_handler)
