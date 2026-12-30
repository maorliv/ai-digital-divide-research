"""End to end refusals (Spec 04, task 2.2; Requirements 2, 3 and 5.5; design LD-5, I-3).

The application is composed by the real `main.py` in Full V1 with contract-conforming fakes of
`participants` and `runtime`. A refused or failed request never reaches the handler, so it calls
no source and writes no row.
"""

import uuid

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import text

from tests.fakes.ai_interaction import (
    ActivityNotFound,
    FakeActivityContext,
    FakeIdentity,
    FakeSource,
    NotAssigned,
    full_app,
)

URL = "/api/v1/ai-interaction/activities/{}/messages"
CREDENTIAL = "synthetic-credential"
INVALID_BODY = {"participant_id": str(uuid.uuid4()), "content": 5}
REFUSED_401 = {"detail": {"code": "invalid_credential"}}
REFUSED_403 = {"detail": {"code": "chat_unavailable"}}
TECHNICAL = {"detail": {"code": "technical_failure"}}


@pytest.fixture
def conn(db_connection):
    cfg = Config("alembic.ini")
    cfg.attributes["connection"] = db_connection
    command.upgrade(cfg, "head")
    return db_connection


def _rows(conn) -> int:
    return conn.execute(text("SELECT count(*) FROM interaction_record")).scalar_one()


@pytest.fixture
def setup():
    identity, activity = FakeIdentity(), FakeActivityContext()
    identity.issue(CREDENTIAL)
    return identity, activity, TestClient(full_app(identity, activity))


def _send(client, headers, body, activity_id=None):
    return client.post(URL.format(activity_id or uuid.uuid4()), json=body, headers=headers)


@pytest.mark.parametrize(
    "headers",
    [{}, {"Authorization": "Bearer unknown"}, {"Authorization": f"Token {CREDENTIAL}"}],
    ids=["missing", "invalid", "not-bearer"],
)
def test_invalid_credential_with_invalid_body_is_401_not_422(conn, setup, headers):
    _, activity, client = setup
    before = _rows(conn)
    response = _send(client, headers, INVALID_BODY)
    assert response.status_code == 401
    assert response.json() == REFUSED_401
    assert response.headers["WWW-Authenticate"] == "Bearer"
    assert client.get(URL.format(uuid.uuid4()), headers=headers).json() == REFUSED_401
    assert activity.calls == []
    assert _rows(conn) == before


@pytest.mark.parametrize(
    "outcome",
    ["denied", "inactive", "denied_inactive", "not_assigned", "activity_not_found"],
)
@pytest.mark.parametrize("body", [INVALID_BODY, {"request_key": str(uuid.uuid4()), "content": "x"}])
def test_refusal_carries_no_activity_data_even_with_body_errors(conn, setup, outcome, body):
    _, activity, client = setup
    if outcome == "not_assigned":
        activity.error = NotAssigned()
    elif outcome == "activity_not_found":
        activity.error = ActivityNotFound()
    else:
        activity.set(ai_access_allowed=outcome == "inactive", activity_active=outcome == "denied")
    before = _rows(conn)
    activity_id = uuid.uuid4()
    headers = {"Authorization": f"Bearer {CREDENTIAL}"}

    response = _send(client, headers, body, activity_id)

    assert response.status_code == 403
    assert response.json() == REFUSED_403
    assert str(activity_id) not in response.text
    assert client.get(URL.format(activity_id), headers=headers).json() == REFUSED_403
    assert _rows(conn) == before


@pytest.mark.parametrize("failing", ["identity", "context"])
def test_technical_failure_is_distinguishable_and_serves_nothing(conn, setup, failing):
    identity, activity, client = setup
    (identity if failing == "identity" else activity).error = OSError("synthetic outage")
    before = _rows(conn)
    headers = {"Authorization": f"Bearer {CREDENTIAL}"}

    response = _send(client, headers, INVALID_BODY)

    assert response.status_code == 503
    assert response.json() == TECHNICAL
    assert client.get(URL.format(uuid.uuid4()), headers=headers).json() == TECHNICAL
    assert _rows(conn) == before


def test_authorized_request_with_a_client_participant_id_is_rejected(conn, setup):
    _, _, client = setup
    before = _rows(conn)
    body = {"request_key": str(uuid.uuid4()), "content": "x", "participant_id": str(uuid.uuid4())}
    response = _send(client, {"Authorization": f"Bearer {CREDENTIAL}"}, body)
    assert response.status_code == 422
    assert [e["type"] for e in response.json()["detail"]] == ["extra_forbidden"]
    assert _rows(conn) == before


def test_only_an_allowed_active_context_reaches_the_handler(chat_session, clock):
    identity, activity, source = FakeIdentity(), FakeActivityContext(), FakeSource()
    identity.issue(CREDENTIAL)
    client = TestClient(
        full_app(identity, activity, session=chat_session, clock=clock, source=source)
    )
    conn = chat_session.connection()
    before = _rows(conn)
    headers = {"Authorization": f"Bearer {CREDENTIAL}"}
    body = {"request_key": str(uuid.uuid4()), "content": "synthetic message"}
    assert _send(client, headers, body).status_code == 200
    history = client.get(URL.format(uuid.uuid4()), headers=headers)
    assert history.status_code == 200
    assert history.json() == {"messages": []}
    assert len(activity.calls) == 2
    assert len(source.calls) == 1
    assert _rows(conn) == before + 2
