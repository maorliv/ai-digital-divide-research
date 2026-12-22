import logging
import socket
import threading
import time

import httpx
import uvicorn
from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.testclient import TestClient
from pydantic import BaseModel, ConfigDict

from app.core.errors import (
    UNKNOWN_FIELD_PLACEHOLDER,
    register_exception_handlers,
    sanitize_validation_errors,
)
from app.core.routing import researcher_router
from app.main import app as main_app

SENTINEL = "SENTINEL-secret-value"


class Inner(BaseModel):
    value: int


class Nested(BaseModel):
    scores: dict[str, int]
    items: dict[str, Inner]
    rows: list[Inner]


class Body(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: int


def _app() -> FastAPI:
    app = FastAPI()
    register_exception_handlers(app)

    @app.post("/echo")
    def echo(body: Body) -> dict:
        return {"name": body.name}

    @app.post("/nested")
    def nested(body: Nested) -> dict:
        return {}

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


def _all_segments(detail):
    return [segment for item in detail for segment in item["loc"]]


def test_nested_mapping_key_is_replaced_in_every_error_type(caplog):
    caplog.set_level(logging.DEBUG)
    client = TestClient(_app())
    response = client.post(
        "/nested",
        json={
            "scores": {f"k{SENTINEL}": "not-an-int"},
            "items": {f"m{SENTINEL}": {"value": "x"}},
            "rows": [{"value": "y"}],
        },
    )
    assert response.status_code == 422
    detail = response.json()["detail"]
    types = {item["type"] for item in detail}
    assert "extra_forbidden" not in types
    assert UNKNOWN_FIELD_PLACEHOLDER in _all_segments(detail)
    assert ["body", "rows", 0, "value"] in [item["loc"] for item in detail]
    assert ["body", "items", UNKNOWN_FIELD_PLACEHOLDER, "value"] in [item["loc"] for item in detail]
    assert SENTINEL not in response.text
    assert SENTINEL not in caplog.text


def test_every_loc_segment_is_rebuilt_from_known_names():
    known = frozenset({"body", "name"})
    errors = [
        {"type": "int_parsing", "loc": ("body", "name", SENTINEL, 3, True), "input": SENTINEL},
        {"type": "missing", "loc": (SENTINEL,), "ctx": {"x": SENTINEL}},
    ]
    detail = sanitize_validation_errors(errors, known)
    assert detail[0]["loc"] == [
        "body",
        "name",
        UNKNOWN_FIELD_PLACEHOLDER,
        3,
        UNKNOWN_FIELD_PLACEHOLDER,
    ]
    assert detail[1]["loc"] == [UNKNOWN_FIELD_PLACEHOLDER]
    assert SENTINEL not in str(detail)


def test_unexpected_error_does_not_propagate_to_the_server():
    # TestClient re-raises whatever escapes the application, which is what the ASGI
    # server would log with the exception text.
    client = TestClient(_app())
    response = client.get("/boom")
    assert response.status_code == 500
    assert response.json() == {"detail": "Internal server error"}


def test_unexpected_error_text_stays_out_of_the_uvicorn_log(caplog):
    caplog.set_level(logging.DEBUG)
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    server = uvicorn.Server(
        uvicorn.Config(_app(), host="127.0.0.1", port=port, log_config=None, log_level="debug")
    )
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    try:
        deadline = time.monotonic() + 10
        while not server.started:
            assert time.monotonic() < deadline, "uvicorn did not start"
            time.sleep(0.05)
        response = httpx.get(f"http://127.0.0.1:{port}/boom", timeout=5)
    finally:
        server.should_exit = True
        thread.join(timeout=10)
    assert response.status_code == 500
    assert "unhandled error: RuntimeError" in caplog.text
    assert SENTINEL not in caplog.text
    assert "Traceback" not in caplog.text
