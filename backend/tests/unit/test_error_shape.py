import logging

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.testclient import TestClient
from pydantic import BaseModel, ConfigDict

from app.core.errors import register_exception_handlers
from app.core.routing import researcher_router
from app.main import app as main_app

SENTINEL = "SENTINEL-secret-value"


class Body(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: int


def _app() -> FastAPI:
    app = FastAPI()
    register_exception_handlers(app)

    @app.post("/echo")
    def echo(body: Body) -> dict:
        return {"name": body.name}

    @app.get("/boom")
    def boom() -> None:
        raise RuntimeError(SENTINEL)

    return app


def test_validation_error_keeps_standard_shape_without_input(caplog):
    caplog.set_level(logging.DEBUG)
    client = TestClient(_app())
    response = client.post("/echo", json={"name": SENTINEL, f"x{SENTINEL}": 1})
    assert response.status_code == 422
    body = response.json()
    assert set(body) == {"detail"}
    for item in body["detail"]:
        assert set(item) == {"type", "loc", "msg"}
    assert SENTINEL not in response.text
    assert SENTINEL not in caplog.text


def test_unexpected_error_returns_generic_detail(caplog):
    client = TestClient(_app(), raise_server_exceptions=False)
    response = client.get("/boom")
    assert response.status_code == 500
    assert response.json() == {"detail": "Internal server error"}
    assert SENTINEL not in caplog.text


def test_main_app_registers_handlers_and_researcher_area():
    assert RequestValidationError in main_app.exception_handlers
    assert Exception in main_app.exception_handlers
    assert researcher_router.prefix == "/api/v1/researcher"
