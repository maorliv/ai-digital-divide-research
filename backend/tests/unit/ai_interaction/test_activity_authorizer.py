"""Per-request enforcement (Spec 04, task 2.2; design Per-request enforcement, LD-5, U-1).

A request that reaches the handler is served. Both routes reach a recording chat service (200),
so any other status shows the request stopped before anything was served, and only an
authorized request reaches the service, hence the source and the store.
"""

import itertools
import uuid
from datetime import UTC, datetime
from typing import Annotated

import pytest
from fastapi import Depends
from fastapi.testclient import TestClient

from app.core.database import get_session
from app.modules.ai_interaction.authorization import ActivityAuthorizer
from app.modules.ai_interaction.errors import (
    CHAT_UNAVAILABLE,
    INVALID_CREDENTIAL,
    Refusal,
    TechnicalFailure,
)
from app.modules.ai_interaction.gateways import ParticipantsGateway, RuntimeGateway
from app.modules.ai_interaction.router import get_chat_service
from app.modules.ai_interaction.service import build_turn
from tests.fakes.ai_interaction import (
    ActivityNotFound,
    FakeActivityContext,
    FakeIdentity,
    NotAssigned,
    full_app,
)

URL = "/api/v1/ai-interaction/activities/{}/messages"
CREDENTIAL = "synthetic-credential"
# Stands for the request's session; the fakes never use it.
SESSION = object()
SERVED = {"post": 200, "get": 200}
NOW = datetime(2026, 1, 1, 12, 0, tzinfo=UTC)

IDENTIFICATIONS = ["valid", "missing", "not_bearer", "invalid", "technical"]
CONTEXTS = [
    "allowed_active",
    "allowed_inactive",
    "denied_active",
    "denied_inactive",
    "not_assigned",
    "activity_not_found",
    "technical",
]


class RecordingChatService:
    def __init__(self) -> None:
        self.calls: list = []

    def send_message(self, auth, request, received_at):
        self.calls.append(auth)
        return build_turn(1, request.content, "synthetic reply", received_at, NOW)

    def get_history(self, auth):
        self.calls.append(auth)
        return []


def _client(identity: FakeIdentity, activity: FakeActivityContext):
    app = full_app(identity, activity)
    service = RecordingChatService()
    app.dependency_overrides[get_chat_service] = lambda: service
    return TestClient(app), service


def _headers(identification: str) -> dict[str, str]:
    return {
        "valid": {"Authorization": f"Bearer {CREDENTIAL}"},
        "missing": {},
        "not_bearer": {"Authorization": f"Basic {CREDENTIAL}"},
        "invalid": {"Authorization": "Bearer unknown-credential"},
        "technical": {"Authorization": f"Bearer {CREDENTIAL}"},
    }[identification]


def _set_context(fake: FakeActivityContext, outcome: str) -> None:
    flags = {
        "allowed_active": (True, True),
        "allowed_inactive": (True, False),
        "denied_active": (False, True),
        "denied_inactive": (False, False),
    }
    if outcome in flags:
        fake.set(*flags[outcome])
    else:
        fake.error = {
            "not_assigned": NotAssigned(),
            "activity_not_found": ActivityNotFound(),
            "technical": ConnectionError("synthetic outage"),
        }[outcome]


def _expected(method: str, identification: str, context: str) -> tuple[int, dict | None]:
    if identification in ("missing", "not_bearer", "invalid"):
        return 401, {"detail": {"code": INVALID_CREDENTIAL}}
    if identification == "technical" or context == "technical":
        return 503, {"detail": {"code": "technical_failure"}}
    if context == "allowed_active":
        return SERVED[method], None
    return 403, {"detail": {"code": CHAT_UNAVAILABLE}}


@pytest.mark.parametrize("method", ["post", "get"])
@pytest.mark.parametrize(
    ("identification", "context"), list(itertools.product(IDENTIFICATIONS, CONTEXTS))
)
def test_authorization_matrix(method, identification, context):
    identity, activity = FakeIdentity(), FakeActivityContext()
    participant_id = identity.issue(CREDENTIAL)
    if identification == "technical":
        identity.error = TimeoutError("synthetic outage")
    _set_context(activity, context)
    client, service = _client(identity, activity)
    activity_id = uuid.uuid4()
    kwargs = {"headers": _headers(identification)}
    if method == "post":
        kwargs["json"] = {"request_key": str(uuid.uuid4()), "content": "synthetic message"}

    response = getattr(client, method)(URL.format(activity_id), **kwargs)

    status, body = _expected(method, identification, context)
    assert response.status_code == status
    if body is not None:
        assert response.json() == body
    identified = identification == "valid"
    # Exactly one fresh context read per identified request, for that participant and activity.
    assert activity.calls == ([(participant_id, activity_id)] if identified else [])
    served = status == SERVED[method]
    assert [(a.participant_id, a.activity_id) for a in service.calls] == (
        [(participant_id, activity_id)] if served else []
    )


@pytest.mark.parametrize("method", ["post", "get"])
def test_the_context_read_receives_the_request_session(method):
    # Decision 9 of shared-conventions.md: the provider read takes the caller's session first.
    identity, activity = FakeIdentity(), FakeActivityContext()
    identity.issue(CREDENTIAL)
    app = full_app(identity, activity)
    opened, received = [], []

    def new_session():
        # A new object per resolution, so a second session would be visible.
        opened.append(object())
        yield opened[-1]

    def chat_service(db: Annotated[object, Depends(get_session)]):
        received.append(db)
        return RecordingChatService()

    app.dependency_overrides[get_session] = new_session
    app.dependency_overrides[get_chat_service] = chat_service
    kwargs = {"headers": _headers("valid")}
    if method == "post":
        kwargs["json"] = {"request_key": str(uuid.uuid4()), "content": "synthetic message"}

    response = getattr(TestClient(app), method)(URL.format(uuid.uuid4()), **kwargs)

    assert response.status_code == SERVED[method]
    # One session per request, shared by the authorization read and the chat service.
    assert len(opened) == 1
    assert activity.sessions == opened
    assert received == opened


def test_context_is_read_fresh_on_every_request():
    identity, activity = FakeIdentity(), FakeActivityContext()
    identity.issue(CREDENTIAL)
    client, _ = _client(identity, activity)
    url = URL.format(uuid.uuid4())
    headers = _headers("valid")

    assert client.get(url, headers=headers).status_code == SERVED["get"]
    activity.set(ai_access_allowed=True, activity_active=False)
    assert client.get(url, headers=headers).status_code == 403
    activity.set(ai_access_allowed=True, activity_active=True)
    assert client.get(url, headers=headers).status_code == SERVED["get"]
    assert len(activity.calls) == 3
    assert len(identity.calls) == 3


def test_identity_comes_from_the_credential_only():
    identity, activity = FakeIdentity(), FakeActivityContext()
    participant_id = identity.issue(CREDENTIAL)
    client, service = _client(identity, activity)
    other_participant = uuid.uuid4()
    activity_id = uuid.uuid4()

    response = client.post(
        URL.format(activity_id),
        params={"participant_id": str(other_participant)},
        json={
            "request_key": str(uuid.uuid4()),
            "content": "synthetic message",
            "participant_id": str(other_participant),
        },
        headers=_headers("valid"),
    )

    assert response.status_code == 422
    assert [(e["loc"], e["type"]) for e in response.json()["detail"]] == [
        (["body", "participant_id"], "extra_forbidden")
    ]
    assert activity.calls == [(participant_id, activity_id)]
    assert service.calls == []


@pytest.mark.parametrize("credential", [None, ""])
def test_authorizer_refuses_without_a_credential_and_calls_nothing(credential):
    identity, activity = FakeIdentity(), FakeActivityContext()
    authorizer = ActivityAuthorizer(ParticipantsGateway(identity), RuntimeGateway(activity))
    with pytest.raises(Refusal) as refusal:
        authorizer.authorize(SESSION, credential, uuid.uuid4())
    assert refusal.value.code == INVALID_CREDENTIAL
    assert identity.calls == [] and activity.calls == []


def test_authorizer_returns_the_identified_participant():
    identity, activity = FakeIdentity(), FakeActivityContext()
    participant_id = identity.issue(CREDENTIAL)
    authorizer = ActivityAuthorizer(ParticipantsGateway(identity), RuntimeGateway(activity))
    activity_id = uuid.uuid4()
    auth = authorizer.authorize(SESSION, CREDENTIAL, activity_id)
    assert (auth.participant_id, auth.activity_id) == (participant_id, activity_id)


@pytest.mark.parametrize("failing", ["identity", "context"])
def test_authorizer_reports_technical_failures_apart_from_refusals(failing):
    identity, activity = FakeIdentity(), FakeActivityContext()
    identity.issue(CREDENTIAL)
    (identity if failing == "identity" else activity).error = RuntimeError("synthetic")
    authorizer = ActivityAuthorizer(ParticipantsGateway(identity), RuntimeGateway(activity))
    with pytest.raises(TechnicalFailure) as failure:
        authorizer.authorize(SESSION, CREDENTIAL, uuid.uuid4())
    assert failure.value.reason == (
        "identification_failed" if failing == "identity" else "context_failed"
    )
