"""Entry by code and per-request identification (Spec 03, task 2.1; Requirements 1.1 to 1.3,
1.8 to 1.10). The `participants` and `experiments` providers are contract-conforming fakes.

The cancellation clause of 1.3 is not exercised because cancellation is not in the release.
"""

import re
import uuid
from collections.abc import Iterator

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.clock import get_clock
from app.core.database import get_session
from app.main import app
from app.modules.runtime.router import get_experiments_gateway, get_participants_gateway
from tests.fakes.experiments import FakeExperiments
from tests.fakes.participants import FakeParticipants

ENTRY = "/api/v1/runtime/entry"
CODE = "SYN-001"
BOOTSTRAP = {
    "stage": "ready_to_start",
    "current_activity_id": None,
    "position": None,
    "total": None,
    "activity_state": None,
}


@pytest.fixture
def session(db_connection) -> Iterator[Session]:
    cfg = Config("alembic.ini")
    cfg.attributes["connection"] = db_connection
    command.upgrade(cfg, "head")
    with Session(bind=db_connection, join_transaction_mode="create_savepoint") as db:
        yield db


@pytest.fixture
def participants(clock) -> FakeParticipants:
    return FakeParticipants(clock)


@pytest.fixture
def client(session, participants, clock) -> Iterator[TestClient]:
    app.dependency_overrides[get_session] = lambda: session
    app.dependency_overrides[get_participants_gateway] = lambda: participants
    app.dependency_overrides[get_experiments_gateway] = FakeExperiments
    app.dependency_overrides[get_clock] = lambda: clock
    yield TestClient(app, raise_server_exceptions=False)
    app.dependency_overrides.clear()


def _assigned(participants: FakeParticipants, code: str = CODE) -> uuid.UUID:
    participant_id = participants.add_participant(code)
    participants.assign(participant_id, uuid.uuid4(), uuid.uuid4(), uuid.uuid4())
    return participant_id


def _runtime_row_count(session: Session) -> int:
    return session.execute(
        text(
            "SELECT (SELECT count(*) FROM participation)"
            " + (SELECT count(*) FROM activity_progress)"
            " + (SELECT count(*) FROM submission)"
        )
    ).scalar_one()


def _protected_routes() -> list[tuple[str, str]]:
    """Every runtime operation in the OpenAPI schema except entry, with path ids filled in."""
    routes = []
    for path, operations in app.openapi()["paths"].items():
        if not path.startswith("/api/v1/runtime/") or path == ENTRY:
            continue
        concrete = re.sub(r"\{[^}]+\}", lambda _: str(uuid.uuid4()), path)
        routes.extend((method.upper(), concrete) for method in sorted(operations))
    return routes


@pytest.mark.parametrize("code", ["000000", "not a code", ""])
def test_unknown_or_malformed_code_is_rejected_without_a_session(
    client, participants, session, code
):
    _assigned(participants)
    response = client.post(ENTRY, json={"participant_code": code})
    assert response.status_code == 404
    assert response.json() == {"detail": {"code": "unknown_code"}}
    assert _runtime_row_count(session) == 0


def test_no_assignment_returns_the_distinct_error_and_no_credential(client, participants, session):
    participants.add_participant(CODE)
    response = client.post(ENTRY, json={"participant_code": CODE})
    assert response.status_code == 409
    assert response.json() == {"detail": {"code": "no_path_assigned"}}
    assert participants.calls["lock_assignment"] == 0
    assert _runtime_row_count(session) == 0


def test_an_unlocked_assignment_is_accepted(client, participants):
    participant_id = _assigned(participants)
    response = client.post(ENTRY, json={"participant_code": CODE})
    assert response.status_code == 200
    body = response.json()
    assert body["session"] == BOOTSTRAP
    assert participants.identify_participant(body["credential"]) == participant_id


def test_entry_requests_no_lock_and_creates_no_runtime_row(client, participants, session):
    _assigned(participants)
    assert client.post(ENTRY, json={"participant_code": CODE}).status_code == 200
    assert participants.calls["resolve_entry"] == 1
    assert participants.calls["lock_assignment"] == 0
    assert _runtime_row_count(session) == 0


def test_repeated_entry_returns_the_same_session_state(client, participants, session):
    participant_id = _assigned(participants)
    first = client.post(ENTRY, json={"participant_code": CODE}).json()
    second = client.post(ENTRY, json={"participant_code": CODE}).json()
    assert first["session"] == second["session"] == BOOTSTRAP
    # A later entry does not invalidate an earlier credential (contract, Credential).
    assert participants.identify_participant(first["credential"]) == participant_id
    assert participants.identify_participant(second["credential"]) == participant_id
    assert participants.calls["lock_assignment"] == 0
    assert _runtime_row_count(session) == 0


@pytest.mark.parametrize(
    "headers",
    [{}, {"Authorization": "Basic abc"}, {"Authorization": "Bearer not-a-credential"}],
    ids=["missing", "not-bearer", "unrecognized"],
)
def test_an_invalid_credential_denies_every_protected_route(client, participants, headers):
    _assigned(participants)
    routes = _protected_routes()
    assert routes
    for method, path in routes:
        response = client.request(method, path, headers=headers)
        assert response.status_code == 401, (method, path)
        assert response.json() == {"detail": {"code": "invalid_credential"}}
    # Identification is the only provider call: nothing runs after the denial.
    assert set(participants.calls) <= {"identify_participant"}


def test_a_valid_credential_is_identified_once_per_protected_request(client, participants):
    _assigned(participants)
    credential = client.post(ENTRY, json={"participant_code": CODE}).json()["credential"]
    routes = _protected_routes()
    assert routes
    for method, path in routes:
        response = client.request(method, path, headers={"Authorization": f"Bearer {credential}"})
        assert response.status_code != 401, (method, path)
    assert participants.calls["identify_participant"] == len(routes)
