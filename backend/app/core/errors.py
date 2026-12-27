import logging
import uuid
from http import HTTPStatus
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

logger = logging.getLogger(__name__)

# Fixed text per error type: FastAPI's default text can quote the offending value.
_FALLBACK_MSG = "Invalid value"
_MSG_BY_TYPE = {
    "missing": "Field required",
    "extra_forbidden": "Unknown field",
    "uuid_parsing": "Invalid identifier",
    "json_invalid": "Invalid JSON",
}

# Spec 04 LD-15: any loc segment that is not a known schema name or an integer index.
UNKNOWN_FIELD_PLACEHOLDER = "<unknown_field>"
_LOCATION_KINDS = frozenset({"body", "path", "query", "header", "cookie"})
_INTERNAL_SERVER_ERROR = {"detail": "Internal server error"}


def _collect_schema_names(node: Any, names: set[str]) -> None:
    if isinstance(node, dict):
        properties = node.get("properties")
        if isinstance(properties, dict):
            names.update(key for key in properties if isinstance(key, str))
        if node.get("in") in _LOCATION_KINDS and isinstance(node.get("name"), str):
            names.add(node["name"])
        for value in node.values():
            _collect_schema_names(value, names)
    elif isinstance(node, list):
        for value in node:
            _collect_schema_names(value, names)


def known_schema_names(app: FastAPI) -> frozenset[str]:
    """Field and parameter names declared by the application's own OpenAPI schema."""
    cached = getattr(app.state, "known_schema_names", None)
    if cached is not None:
        return cached
    names: set[str] = set(_LOCATION_KINDS)
    try:
        _collect_schema_names(app.openapi(), names)
    except Exception:
        # Fail closed: without a schema every non-location segment becomes the placeholder.
        logger.error("could not build the validation location allowlist")
        names = set(_LOCATION_KINDS)
    result = frozenset(names)
    app.state.known_schema_names = result
    return result


def _sanitize_segment(segment: Any, known: frozenset[str]) -> str | int:
    # bool is an int subclass; only genuine integer indices are kept.
    if type(segment) is int:
        return segment
    if isinstance(segment, str) and segment in known:
        return segment
    return UNKNOWN_FIELD_PLACEHOLDER


def sanitize_validation_errors(
    errors: list[dict], known: frozenset[str] = _LOCATION_KINDS
) -> list[dict]:
    """Keep the standard 422 `detail` shape; rebuild `loc`, fix `msg`, drop `input` and `ctx`."""
    sanitized = []
    for error in errors:
        error_type = str(error.get("type", ""))
        sanitized.append(
            {
                "type": error_type,
                "loc": [_sanitize_segment(s, known) for s in error.get("loc", ())],
                "msg": _MSG_BY_TYPE.get(error_type, _FALLBACK_MSG),
            }
        )
    return sanitized


def correlation_id(request: Request) -> str:
    """A server-generated id shared by the log lines of one request (Spec 04 LD-14, LD-15).

    It is never taken from a client header, so no client text reaches a log through it.
    """
    value = getattr(request.state, "correlation_id", None)
    if value is None:
        value = uuid.uuid4().hex
        request.state.correlation_id = value
    return value


def _route_path(request: Request) -> str | None:
    # The path template, never the concrete path, which holds identifiers.
    return getattr(request.scope.get("route"), "path", None)


async def validation_error_handler(request: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, RequestValidationError)
    detail = sanitize_validation_errors(list(exc.errors()), known_schema_names(request.app))
    logger.info(
        "request validation failed: route=%s correlation_id=%s errors=%s",
        _route_path(request),
        correlation_id(request),
        [{"type": d["type"], "loc": d["loc"]} for d in detail],
    )
    return JSONResponse(status_code=HTTPStatus.UNPROCESSABLE_ENTITY, content={"detail": detail})


async def unexpected_error_handler(request: Request, exc: Exception) -> JSONResponse:
    logger.error("unhandled error: %s", type(exc).__name__)
    return JSONResponse(
        status_code=HTTPStatus.INTERNAL_SERVER_ERROR, content=_INTERNAL_SERVER_ERROR
    )


class UnexpectedErrorMiddleware:
    """Answer unexpected exceptions here instead of letting them reach the ASGI server.

    Starlette's ServerErrorMiddleware re-raises after calling the Exception handler, and the
    ASGI server (uvicorn) then logs the full traceback with the exception text. Catching the
    exception inside the application keeps that text out of the server log.
    """

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        response_started = False

        async def _send(message: Message) -> None:
            nonlocal response_started
            if message["type"] == "http.response.start":
                response_started = True
            await send(message)

        try:
            await self.app(scope, receive, _send)
        except Exception as exc:
            logger.error("unhandled error: %s", type(exc).__name__)
            if not response_started:
                response = JSONResponse(
                    status_code=HTTPStatus.INTERNAL_SERVER_ERROR, content=_INTERNAL_SERVER_ERROR
                )
                await response(scope, receive, send)


def register_exception_handlers(app: FastAPI) -> None:
    """The single application-level registration point for shared error handling.

    The validation sanitizer is registered here for every module (Spec 04 JD-8, DG-15).
    """
    app.add_exception_handler(RequestValidationError, validation_error_handler)
    app.add_exception_handler(Exception, unexpected_error_handler)
    app.add_middleware(UnexpectedErrorMiddleware)
