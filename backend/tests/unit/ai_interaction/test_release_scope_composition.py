"""Release scope composition (Spec 04, task 2.1; Requirements 1.1, 1.2; design C2, JD-4, U-8)."""

import json
import sys
import uuid

from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app
from scripts import export_openapi

MODULE_PREFIX = "/api/v1/ai-interaction"
MESSAGES = f"{MODULE_PREFIX}/activities/{{activity_id}}/messages"


def _app(scope: str):
    return create_app(Settings(_env_file=None, release_scope=scope))


def _url() -> str:
    return MESSAGES.format(activity_id=uuid.uuid4())


def test_minimum_has_no_ai_interaction_path_and_returns_404():
    app = _app("minimum")
    assert not [p for p in app.openapi()["paths"] if p.startswith(MODULE_PREFIX)]
    client = TestClient(app)
    assert client.post(_url(), json={}).status_code == 404
    assert client.get(_url()).status_code == 404


def test_full_has_exactly_the_two_message_routes():
    app = _app("full")
    paths = {
        p: set(ops) for p, ops in app.openapi()["paths"].items() if p.startswith(MODULE_PREFIX)
    }
    assert paths == {MESSAGES: {"post", "get"}}
    client = TestClient(app)
    assert client.post(_url()).status_code != 404
    assert client.get(_url()).status_code != 404


def test_openapi_export_uses_the_full_schema(tmp_path, monkeypatch):
    monkeypatch.setenv("RELEASE_SCOPE", "minimum")
    output = tmp_path / "openapi.json"
    monkeypatch.setattr(sys, "argv", ["export_openapi.py", str(output)])
    assert export_openapi.main() == 0
    assert MESSAGES in json.loads(output.read_text(encoding="utf-8"))["paths"]
