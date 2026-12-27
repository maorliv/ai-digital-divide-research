"""Contract-conforming fakes of the two providers `ai_interaction` consumes.

`identify_participant` follows `participant-entry-and-assignment.md` and
`get_activity_context` follows `runtime-activity-context.md`, with the contract's error names.
"""

from dataclasses import dataclass

from fastapi import FastAPI

from app.core.config import Settings
from app.core.ids import EntityId, new_id
from app.main import create_app
from app.modules.ai_interaction.gateways import ParticipantsGateway, RuntimeGateway
from app.modules.ai_interaction.router import get_participants_gateway, get_runtime_gateway
from app.modules.runtime.errors import ActivityNotFound, NotAssigned
from app.modules.runtime.gateways import InvalidCredential

__all__ = ["ActivityNotFound", "FakeActivityContext", "FakeIdentity", "NotAssigned", "full_app"]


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
        self.error: Exception | None = None

    def set(self, ai_access_allowed: bool, activity_active: bool) -> None:
        self.context = Context(ai_access_allowed, activity_active)

    def __call__(self, participant_id: EntityId, activity_id: EntityId) -> Context:
        self.calls.append((participant_id, activity_id))
        if self.error is not None:
            raise self.error
        return self.context


def full_app(identity: FakeIdentity, context: FakeActivityContext) -> FastAPI:
    """The application composed by the real `main.py` in Full V1, with fake providers."""
    app = create_app(Settings(_env_file=None, release_scope="full"))
    app.dependency_overrides[get_participants_gateway] = lambda: ParticipantsGateway(identity)
    app.dependency_overrides[get_runtime_gateway] = lambda: RuntimeGateway(context)
    return app
