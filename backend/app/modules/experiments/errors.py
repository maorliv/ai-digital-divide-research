"""Domain exceptions of the experiments module and their single HTTP mapping.

Validation errors are not listed here: they use the standard FastAPI 422 list shape.
Every other researcher-route error is `{"detail": {"code": <CODE>}}` with a code from the
closed set below. Exceptions carry ids and codes only, never researcher-entered text.
"""

import logging
from dataclasses import dataclass
from http import HTTPStatus

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

logger = logging.getLogger(__name__)


class ExperimentsError(Exception):
    """Base class of every domain exception raised by the experiments module."""


class ExperimentFrozen(ExperimentsError):
    """A definition edit was attempted on a frozen experiment."""


class EditConflict(ExperimentsError):
    """The submitted `version` differs from the stored row."""


class ExperimentBusy(ExperimentsError):
    """Lock timeout, or no consistent definition snapshot was reached. Retryable."""


class ExperimentNotFound(ExperimentsError):
    pass


class TaskNotFound(ExperimentsError):
    pass


class PathNotFound(ExperimentsError):
    pass


class TaskVariantNotFound(ExperimentsError):
    pass


class StoredDefinitionInvalid(ExperimentsError):
    """A loaded experiment lacks one of its two conditions."""


class StoredContentInvalid(ExperimentsError):
    """Stored variant content fails its model on read."""


class DefinitionRefNotFound(ExperimentsError):
    """A definition reference does not match the entity. Cross-module only."""


class PathNotInExperiment(ExperimentsError):
    pass


class PathNotAssignable(ExperimentsError):
    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


class ConfirmationRequired(ExperimentsError):
    pass


class ConfirmationStale(ExperimentsError):
    pass


@dataclass(frozen=True)
class HttpMapping:
    status: HTTPStatus
    code: str


# Closed set of non-validation `detail.code` values.
EXPERIMENT_FROZEN = "EXPERIMENT_FROZEN"
EDIT_CONFLICT = "EDIT_CONFLICT"
EXPERIMENT_BUSY = "EXPERIMENT_BUSY"
EXPERIMENT_NOT_FOUND = "EXPERIMENT_NOT_FOUND"
TASK_NOT_FOUND = "TASK_NOT_FOUND"
PATH_NOT_FOUND = "PATH_NOT_FOUND"
TASK_VARIANT_NOT_FOUND = "TASK_VARIANT_NOT_FOUND"

# One row per exception class. `None` means the error is not exposed as its own HTTP shape:
# cross-module only, or a server fault answered by the generic 500 handler.
HTTP_MAPPING: dict[type[ExperimentsError], HttpMapping | None] = {
    ExperimentFrozen: HttpMapping(HTTPStatus.CONFLICT, EXPERIMENT_FROZEN),
    EditConflict: HttpMapping(HTTPStatus.CONFLICT, EDIT_CONFLICT),
    ExperimentBusy: HttpMapping(HTTPStatus.CONFLICT, EXPERIMENT_BUSY),
    ExperimentNotFound: HttpMapping(HTTPStatus.NOT_FOUND, EXPERIMENT_NOT_FOUND),
    TaskNotFound: HttpMapping(HTTPStatus.NOT_FOUND, TASK_NOT_FOUND),
    PathNotFound: HttpMapping(HTTPStatus.NOT_FOUND, PATH_NOT_FOUND),
    TaskVariantNotFound: HttpMapping(HTTPStatus.NOT_FOUND, TASK_VARIANT_NOT_FOUND),
    StoredDefinitionInvalid: None,
    StoredContentInvalid: None,
    DefinitionRefNotFound: None,
    PathNotInExperiment: None,
    PathNotAssignable: None,
    ConfirmationRequired: None,
    ConfirmationStale: None,
}


def field_validation_error(error_type: str, *field_path: str | int) -> RequestValidationError:
    """A service-level Validation Error in the standard 422 list shape.

    Carries the field location and a stable `type` such as `duplicate_name`, never the value.
    """
    return RequestValidationError(
        [{"type": error_type, "loc": ("body", *field_path), "msg": "Invalid value", "input": None}]
    )


def _make_handler(mapping: HttpMapping):
    async def handler(request: Request, exc: Exception) -> JSONResponse:
        logger.info("experiments error: %s", mapping.code)
        return JSONResponse(status_code=mapping.status, content={"detail": {"code": mapping.code}})

    return handler


def register_experiments_error_handlers(app: FastAPI) -> None:
    """Register the HTTP mapping table; unmapped exceptions fall to the generic 500 handler."""
    for exc_class, mapping in HTTP_MAPPING.items():
        if mapping is not None:
            app.add_exception_handler(exc_class, _make_handler(mapping))
