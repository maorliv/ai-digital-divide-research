"""Error mapping and operational logging (Spec 04, task 2.3; design Error Handling, U-4, U-6)."""

import logging
import uuid

import pytest
from fastapi import APIRouter, FastAPI
from fastapi.testclient import TestClient

from app.core.errors import register_exception_handlers
from app.modules.ai_interaction.errors import (
    CHAT_UNAVAILABLE,
    INVALID_CREDENTIAL,
    TECHNICAL_FAILURE_EVENT,
    FailClosedRoute,
    Refusal,
    RequestKeyReuse,
    TechnicalFailure,
    register_ai_interaction_error_handlers,
)
from tests.fakes.ai_interaction import FakeActivityContext, FakeIdentity, full_app

SENTINEL = "SENTINEL-private-text"
LOGGER = "app.modules.ai_interaction.errors"


class SyntheticDriverError(Exception):
    pass


def _throw(exc: Exception) -> None:
    raise exc


def _raise_from(cause: Exception, reason: str) -> None:
    try:
        raise cause
    except Exception as exc:
        raise TechnicalFailure(reason) from exc


RAISERS = {
    "invalid_credential": lambda: _throw(Refusal(INVALID_CREDENTIAL)),
    "chat_unavailable": lambda: _throw(Refusal(CHAT_UNAVAILABLE)),
    "request_key_reuse": lambda: _throw(RequestKeyReuse(SENTINEL)),
    "technical_failure": lambda: _raise_from(SyntheticDriverError(SENTINEL), "persist_failed"),
    "unexpected": lambda: _throw(KeyError(SENTINEL)),
}

EXPECTED = {
    "invalid_credential": (401, "invalid_credential"),
    "chat_unavailable": (403, "chat_unavailable"),
    "request_key_reuse": (409, "request_key_reuse"),
    "technical_failure": (503, "technical_failure"),
    "unexpected": (503, "technical_failure"),
}


def _app() -> FastAPI:
    app = FastAPI()
    register_exception_handlers(app)
    register_ai_interaction_error_handlers(app)
    router = APIRouter(route_class=FailClosedRoute)

    @router.get("/raise/{name}")
    def raise_named(name: str) -> None:
        RAISERS[name]()

    app.include_router(router)
    return app


@pytest.mark.parametrize("name", list(EXPECTED))
def test_every_exception_maps_to_its_status_and_code(name, caplog):
    caplog.set_level(logging.DEBUG)
    response = TestClient(_app()).get(f"/raise/{name}")
    status, code = EXPECTED[name]
    assert response.status_code == status
    assert response.json() == {"detail": {"code": code}}
    assert SENTINEL not in response.text
    assert "Traceback" not in response.text
    assert ("WWW-Authenticate" in response.headers) == (status == 401)
    assert SENTINEL not in caplog.text


@pytest.mark.parametrize(
    ("name", "reason", "error_class"),
    [
        ("technical_failure", "persist_failed", "SyntheticDriverError"),
        ("unexpected", "unexpected_error", "KeyError"),
    ],
)
def test_technical_failure_writes_one_log_entry_without_content(name, reason, error_class, caplog):
    caplog.set_level(logging.DEBUG)
    TestClient(_app()).get(f"/raise/{name}")
    entries = [r for r in caplog.records if r.name == LOGGER]
    assert len(entries) == 1
    message = entries[0].getMessage()
    assert message.startswith(TECHNICAL_FAILURE_EVENT)
    assert f"reason={reason}" in message
    assert f"error_class={error_class}" in message
    assert "correlation_id=" in message and "http_status=503" in message
    assert SENTINEL not in caplog.text


@pytest.mark.parametrize(
    ("failing", "reason", "error_class"),
    [
        ("identity", "identification_failed", "ConnectionError"),
        ("context", "context_failed", "TimeoutError"),
    ],
)
def test_authorization_failure_log_holds_no_credential_id_or_exception_text(
    failing, reason, error_class, caplog
):
    caplog.set_level(logging.DEBUG)
    credential = f"{SENTINEL}-credential"
    identity, activity = FakeIdentity(), FakeActivityContext()
    participant_id = identity.issue(credential)
    if failing == "identity":
        identity.error = ConnectionError(SENTINEL)
    else:
        activity.error = TimeoutError(SENTINEL)
    activity_id = uuid.uuid4()

    response = TestClient(full_app(identity, activity)).post(
        f"/api/v1/ai-interaction/activities/{activity_id}/messages",
        json={"request_key": str(uuid.uuid4()), "content": f"{SENTINEL}-content"},
        headers={"Authorization": f"Bearer {credential}"},
    )

    assert response.status_code == 503
    entries = [r.getMessage() for r in caplog.records if r.name == LOGGER]
    assert len(entries) == 1
    assert f"reason={reason}" in entries[0] and f"error_class={error_class}" in entries[0]
    assert SENTINEL not in caplog.text
    app_log = "\n".join(r.getMessage() for r in caplog.records if r.name.startswith("app"))
    for secret in (SENTINEL, str(participant_id), str(activity_id), participant_id.hex):
        assert secret not in app_log
        assert secret not in response.text
