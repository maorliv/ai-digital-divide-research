import logging
from http import HTTPStatus

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

logger = logging.getLogger(__name__)

# Fixed text per error type: FastAPI's default text can quote the offending value.
_FALLBACK_MSG = "Invalid value"
_MSG_BY_TYPE = {
    "missing": "Field required",
    "extra_forbidden": "Unknown field",
    "uuid_parsing": "Invalid identifier",
    "json_invalid": "Invalid JSON",
}
UNKNOWN_FIELD_PLACEHOLDER = "<field>"


def sanitize_validation_errors(errors: list[dict]) -> list[dict]:
    """Keep the standard 422 `detail` shape but drop `input`, `ctx` and quoted values."""
    sanitized = []
    for error in errors:
        error_type = str(error.get("type", ""))
        loc = list(error.get("loc", ()))
        if error_type == "extra_forbidden" and loc:
            # The name of an unknown field is client-controlled.
            loc[-1] = UNKNOWN_FIELD_PLACEHOLDER
        sanitized.append(
            {
                "type": error_type,
                "loc": loc,
                "msg": _MSG_BY_TYPE.get(error_type, _FALLBACK_MSG),
            }
        )
    return sanitized


async def validation_error_handler(request: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, RequestValidationError)
    detail = sanitize_validation_errors(list(exc.errors()))
    logger.info(
        "request validation failed: %s",
        [{"type": d["type"], "loc": d["loc"]} for d in detail],
    )
    return JSONResponse(status_code=HTTPStatus.UNPROCESSABLE_ENTITY, content={"detail": detail})


async def unexpected_error_handler(request: Request, exc: Exception) -> JSONResponse:
    logger.error("unhandled error: %s", type(exc).__name__)
    return JSONResponse(
        status_code=HTTPStatus.INTERNAL_SERVER_ERROR,
        content={"detail": "Internal server error"},
    )


def register_exception_handlers(app: FastAPI) -> None:
    """The single application-level registration point for shared error handling."""
    app.add_exception_handler(RequestValidationError, validation_error_handler)
    app.add_exception_handler(Exception, unexpected_error_handler)
