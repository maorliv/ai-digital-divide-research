"""Validation privacy end to end (Spec 04, task 2.3; design Validation, LD-15, U-9, U-10, I-16).

Core privacy gate. The application is composed by the real `main.py`, so the test exercises the
application-level sanitizer that JD-8 (DG-15) selected and fails if it is not active on this
module's routes. Sentinels must not appear in a response body or in a log line, and no row is
created. The handler of this batch answers 501, so no 501 shows that nothing was served.
"""

import logging
import uuid

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.core.errors import UNKNOWN_FIELD_PLACEHOLDER
from tests.fakes.ai_interaction import FakeActivityContext, FakeIdentity, full_app

ROUTE = "/api/v1/ai-interaction/activities/{activity_id}/messages"
SENTINEL = "SENTINEL-7f3a"
CONTENT = f"{SENTINEL}-content"
KEY = f"{SENTINEL}-key"
ACTIVITY = f"{SENTINEL}-activity"
FIELD = f"{SENTINEL}-field"
CREDENTIAL = f"{SENTINEL}-credential"
SENTINELS = (CONTENT, KEY, ACTIVITY, FIELD, CREDENTIAL, SENTINEL)

ALLOWED_TYPES = {"uuid_parsing", "extra_forbidden", "string_type", "missing"}


@pytest.fixture
def conn(db_connection):
    cfg = Config("alembic.ini")
    cfg.attributes["connection"] = db_connection
    command.upgrade(cfg, "head")
    return db_connection


def _rows(conn) -> int:
    return conn.execute(text("SELECT count(*) FROM interaction_record")).scalar_one()


def _url(activity_id: object | None = None) -> str:
    return ROUTE.format(activity_id=activity_id or uuid.uuid4())


CASES = {
    "malformed_key": ("post", _url, {"request_key": KEY, "content": CONTENT}),
    "malformed_activity_id": (
        "post",
        lambda: _url(ACTIVITY),
        {"request_key": str(uuid.uuid4()), "content": CONTENT},
    ),
    "malformed_activity_id_history": ("get", lambda: _url(ACTIVITY), None),
    "unknown_field_name": (
        "post",
        _url,
        {"request_key": str(uuid.uuid4()), "content": CONTENT, FIELD: CONTENT},
    ),
    "wrong_type_content": ("post", _url, {"request_key": str(uuid.uuid4()), "content": [CONTENT]}),
    "missing_key": ("post", _url, {"content": CONTENT}),
}


def _server_log(caplog) -> str:
    # httpx is the test client's own logger and prints the request URL; it is not the server.
    return "\n".join(r.getMessage() for r in caplog.records if not r.name.startswith("httpx"))


@pytest.mark.parametrize("case", list(CASES))
def test_validation_error_exposes_no_submitted_value(conn, case, caplog):
    caplog.set_level(logging.DEBUG)
    identity, activity = FakeIdentity(), FakeActivityContext()
    identity.issue(CREDENTIAL)
    client = TestClient(full_app(identity, activity))
    method, url, body = CASES[case]
    before = _rows(conn)

    kwargs = {"headers": {"Authorization": f"Bearer {CREDENTIAL}"}}
    if body is not None:
        kwargs["json"] = body
    response = getattr(client, method)(url(), **kwargs)

    assert response.status_code == 422
    detail = response.json()["detail"]
    assert set(response.json()) == {"detail"}
    for error in detail:
        assert set(error) == {"loc", "msg", "type"}
        assert error["type"] in ALLOWED_TYPES
    if case == "unknown_field_name":
        assert ["body", UNKNOWN_FIELD_PLACEHOLDER] in [e["loc"] for e in detail]

    log = _server_log(caplog)
    for sentinel in SENTINELS:
        assert sentinel not in response.text
        assert sentinel not in log
    validation_lines = [line for line in log.splitlines() if "request validation failed" in line]
    assert len(validation_lines) == 1
    assert f"route={ROUTE}" in validation_lines[0]
    assert "correlation_id=" in validation_lines[0]
    assert _rows(conn) == before


def test_sentinel_credential_is_never_echoed_or_logged(conn, caplog):
    caplog.set_level(logging.DEBUG)
    identity, activity = FakeIdentity(), FakeActivityContext()
    client = TestClient(full_app(identity, activity))
    before = _rows(conn)
    headers = {"Authorization": f"Bearer {CREDENTIAL}"}

    sent = client.post(_url(), json={"request_key": KEY, FIELD: CONTENT}, headers=headers)
    read = client.get(_url(), headers=headers)

    for response in (sent, read):
        assert response.status_code == 401
        assert response.json() == {"detail": {"code": "invalid_credential"}}
        for sentinel in SENTINELS:
            assert sentinel not in response.text
    log = _server_log(caplog)
    for sentinel in SENTINELS:
        assert sentinel not in log
    assert activity.calls == []
    assert _rows(conn) == before
