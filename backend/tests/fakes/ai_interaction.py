"""Contract-conforming fakes of the two providers `ai_interaction` consumes.

`identify_participant` follows `participant-entry-and-assignment.md` and
`get_activity_context` follows `runtime-activity-context.md`, with the contract's error names.
"""

import threading
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime

from fastapi import FastAPI
from sqlalchemy.orm import Session

from app.core.clock import Clock, FixedClock, get_clock
from app.core.config import Settings
from app.core.database import get_session
from app.core.ids import EntityId, new_id
from app.main import create_app
from app.modules.ai_interaction.gateways import ParticipantsGateway, RuntimeGateway
from app.modules.ai_interaction.mock_source import MockRequest, MockResponse, MockSourceError
from app.modules.ai_interaction.router import (
    get_mock_source,
    get_participants_gateway,
    get_runtime_gateway,
)
from app.modules.runtime.errors import ActivityNotFound, NotAssigned
from app.modules.runtime.gateways import InvalidCredential

__all__ = [
    "ActivityNotFound",
    "FakeActivityContext",
    "FakeIdentity",
    "FakeRuntimeBoundary",
    "FakeSource",
    "NotAssigned",
    "full_app",
]


@dataclass(frozen=True)
class Context:
    ai_access_allowed: bool
    activity_active: bool


class FakeIdentity:
    def __init__(self) -> None:
        self.credentials: dict[str, EntityId] = {}
        self.calls: list[str] = []
        self.error: Exception | None = None

    def issue(self, credential: str) -> EntityId:
        participant_id = new_id()
        self.credentials[credential] = participant_id
        return participant_id

    def __call__(self, credential: str) -> EntityId:
        self.calls.append(credential)
        if self.error is not None:
            raise self.error
        if credential not in self.credentials:
            raise InvalidCredential
        return self.credentials[credential]


class FakeActivityContext:
    """Answers the current value on every call, so a change is seen by the next request."""

    def __init__(self, ai_access_allowed: bool = True, activity_active: bool = True) -> None:
        self.context = Context(ai_access_allowed, activity_active)
        self.calls: list[tuple[EntityId, EntityId]] = []
        # The session each call received, as `get_activity_context` takes it first.
        self.sessions: list[Session] = []
        self.error: Exception | None = None

    def set(self, ai_access_allowed: bool, activity_active: bool) -> None:
        self.context = Context(ai_access_allowed, activity_active)

    def __call__(self, db: Session, participant_id: EntityId, activity_id: EntityId) -> Context:
        self.calls.append((participant_id, activity_id))
        self.sessions.append(db)
        if self.error is not None:
            raise self.error
        return self.context


class FakeRuntimeBoundary:
    """A fake `get_activity_context` that exposes the instants of the end boundary.

    `ended_at` is the receipt time of the confirming submission, and `activity_active` turns
    false only when that submission commits (design, Ordering of chat authorization against the
    Runtime end boundary). It offers no write to ai_interaction: `reads` records every call.
    """

    def __init__(self, clock: FixedClock) -> None:
        self._clock = clock
        self.ended_at: datetime | None = None
        self.committed_at: datetime | None = None
        self.reads: list[bool] = []

    def receive_submission(self) -> None:
        self.ended_at = self._clock.now()

    def commit_submission(self) -> None:
        self.committed_at = self._clock.now()

    def __call__(self, db: Session, participant_id: EntityId, activity_id: EntityId) -> Context:
        active = self.committed_at is None
        self.reads.append(active)
        return Context(ai_access_allowed=True, activity_active=active)


class FakeSource:
    """A contract-conforming MockResponseSource that records its input.

    `gate`, when set, runs inside `generate` before the reply, so a test can block the source
    on an event or a barrier.
    """

    def __init__(self, reply: str = "תשובה סינתטית לבדיקה.") -> None:
        self.reply = reply
        self.error: Exception | None = None
        self.gate: Callable[[], object] | None = None
        self.calls: list[MockRequest] = []
        self.entered = threading.Event()
        self._lock = threading.Lock()

    def generate(self, request: MockRequest) -> MockResponse:
        with self._lock:
            self.calls.append(request)
        self.entered.set()
        if self.gate is not None:
            self.gate()
        if self.error is not None:
            raise MockSourceError("generation_failed") from self.error
        return MockResponse(content=self.reply)


def full_app(
    identity: Callable[[str], EntityId],
    context: Callable[[Session, EntityId, EntityId], Context],
    *,
    session: Session | None = None,
    clock: Clock | None = None,
    source: FakeSource | None = None,
) -> FastAPI:
    """The application composed by the real `main.py` in Full V1, with fake providers."""
    app = create_app(Settings(_env_file=None, release_scope="full"))
    app.dependency_overrides[get_participants_gateway] = lambda: ParticipantsGateway(identity)
    app.dependency_overrides[get_runtime_gateway] = lambda: RuntimeGateway(context)
    if session is not None:
        app.dependency_overrides[get_session] = lambda: session
    if clock is not None:
        app.dependency_overrides[get_clock] = lambda: clock
    if source is not None:
        app.dependency_overrides[get_mock_source] = lambda: source
    return app
