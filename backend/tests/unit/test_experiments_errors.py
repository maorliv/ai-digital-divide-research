import re

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core.errors import register_exception_handlers
from app.modules.experiments import errors
from app.modules.experiments.errors import (
    HTTP_MAPPING,
    ExperimentFrozen,
    ExperimentsError,
    register_experiments_error_handlers,
)


def _all_subclasses(cls: type) -> set[type]:
    found: set[type] = set()
    for sub in cls.__subclasses__():
        found.add(sub)
        found |= _all_subclasses(sub)
    return found


def test_every_exception_class_has_exactly_one_mapping() -> None:
    # A dict key is unique by construction; the check is that none is missing or foreign.
    assert set(HTTP_MAPPING) == _all_subclasses(ExperimentsError)


def test_http_codes_are_unique_upper_snake_case() -> None:
    codes = [m.code for m in HTTP_MAPPING.values() if m is not None]
    assert len(codes) == len(set(codes))
    assert all(re.fullmatch(r"[A-Z]+(_[A-Z]+)*", code) for code in codes)
    assert set(codes) == {
        errors.EXPERIMENT_FROZEN,
        errors.EDIT_CONFLICT,
        errors.EXPERIMENT_BUSY,
        errors.EXPERIMENT_NOT_FOUND,
        errors.TASK_NOT_FOUND,
        errors.PATH_NOT_FOUND,
        errors.TASK_VARIANT_NOT_FOUND,
    }


def test_experiment_frozen_maps_to_409() -> None:
    mapping = HTTP_MAPPING[ExperimentFrozen]
    assert mapping is not None
    assert (int(mapping.status), mapping.code) == (409, "EXPERIMENT_FROZEN")


def test_registered_handlers_answer_with_the_code_shape() -> None:
    app = FastAPI()
    register_exception_handlers(app)
    register_experiments_error_handlers(app)

    @app.get("/frozen")
    def frozen() -> None:
        raise ExperimentFrozen

    @app.get("/missing")
    def missing() -> None:
        raise errors.ExperimentNotFound

    client = TestClient(app, raise_server_exceptions=False)
    response = client.get("/frozen")
    assert response.status_code == 409
    assert response.json() == {"detail": {"code": "EXPERIMENT_FROZEN"}}
    response = client.get("/missing")
    assert response.status_code == 404
    assert response.json() == {"detail": {"code": "EXPERIMENT_NOT_FOUND"}}
