"""Runtime HTTP errors with the real `participants` service (review finding on PR #56).

No gateway is replaced, so an error class that Runtime does not recognize shows up as a 500.
"""

import uuid

import pytest
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import sessionmaker

from app.core.clock import FixedClock, get_clock
from app.core.config import get_settings
from app.modules.participants import service
from app.modules.participants.credentials import issue_credential
from tests.integration.participants.conftest import NOW

SECRET = "r" * 32
ENTRY = "/api/v1/runtime/entry"
SESSION = "/api/v1/runtime/session"
START = "/api/v1/runtime/activities/current/start"


@pytest.fixture(autouse=True)
def real_provider(monkeypatch, committed_engine):
    """The real service, with a known secret and its lock sessions on the test database."""
    settings = get_settings().model_copy(update={"participant_credential_secret": SECRET})
    monkeypatch.setattr(service, "get_settings", lambda: settings)
    monkeypatch.setattr(
        service, "_lock_sessions", sessionmaker(bind=committed_engine, expire_on_commit=False)
    )


def _bearer(participant_id: uuid.UUID, clock=None) -> dict[str, str]:
    credential = issue_credential(SECRET, clock or get_clock(), participant_id)
    return {"Authorization": f"Bearer {credential}"}


def _assert_error(response, status: int, code: str) -> None:
    assert (response.status_code, response.json()) == (status, {"detail": {"code": code}})


@pytest.mark.parametrize("code", ["12345", "abcdef"])
def test_malformed_code_is_404(client, code):
    _assert_error(client.post(ENTRY, json={"participant_code": code}), 404, "unknown_code")


def test_unknown_code_is_404(client, db):
    seed = db.experiment()
    code = db.participant_row(db.participant(seed.experiment_id, seed.path_ids[0])).code
    unknown = f"{(int(code) + 1) % 10**6:06d}"
    _assert_error(client.post(ENTRY, json={"participant_code": unknown}), 404, "unknown_code")


def test_entry_without_an_assignment_is_409(client, db):
    code = db.participant_row(db.participant(db.experiment().experiment_id)).code
    _assert_error(client.post(ENTRY, json={"participant_code": code}), 409, "no_path_assigned")


def test_assigned_participant_enters_and_the_credential_is_accepted(client, db):
    seed = db.experiment()
    code = db.participant_row(db.participant(seed.experiment_id, seed.path_ids[0])).code
    entry = client.post(ENTRY, json={"participant_code": code})
    assert entry.status_code == 200, entry.text
    headers = {"Authorization": f"Bearer {entry.json()['credential']}"}
    assert client.get(SESSION, headers=headers).json()["stage"] == "ready_to_start"


@pytest.mark.parametrize("method, url", [("GET", SESSION), ("POST", START)])
def test_invalid_credential_is_401(client, method, url):
    response = client.request(
        method, url, json={} if method == "POST" else None, headers={"Authorization": "Bearer bad"}
    )
    _assert_error(response, 401, "invalid_credential")


def test_expired_credential_is_401(client):
    # Issued at a fixed past time; the service checks expiry against the system clock.
    headers = _bearer(uuid.uuid4(), FixedClock(NOW))
    _assert_error(client.get(SESSION, headers=headers), 401, "invalid_credential")


def test_start_without_an_assignment_is_409(client, db):
    participant = db.participant(db.experiment().experiment_id)
    response = client.post(START, json={}, headers=_bearer(participant))
    _assert_error(response, 409, "no_path_assigned")
    assert db.participant_row(participant).locked_at is None


def test_start_for_an_unknown_participant_is_503(client):
    response = client.post(START, json={}, headers=_bearer(uuid.uuid4()))
    _assert_error(response, 503, "session_unavailable")


def test_start_with_an_unconfirmed_lock_is_503(client, db, monkeypatch):
    seed = db.experiment()
    participant = db.participant(seed.experiment_id, seed.path_ids[0])

    def lost(*_args, **_kwargs):
        raise OperationalError("lock", {}, OSError("connection lost"))

    monkeypatch.setattr(service, "_lock_participant", lost)
    response = client.post(START, json={}, headers=_bearer(participant))
    _assert_error(response, 503, "session_unavailable")
