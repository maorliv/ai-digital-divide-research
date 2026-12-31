"""The only code of ai_interaction that reaches another module (13.1).

Each gateway defaults to the provider's public service function, resolved at call time so
that a provider that is not merged yet fails closed as a technical failure. Tests replace
the gateway with a fake that uses the contract's DTO and error names. Named contract errors
are recognized by class name, so a fake and the real provider behave the same.
"""

import importlib
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any
from uuid import UUID

from sqlalchemy.orm import Session

from app.modules.ai_interaction.errors import (
    CHAT_UNAVAILABLE,
    INVALID_CREDENTIAL,
    Refusal,
    TechnicalFailure,
)


@dataclass(frozen=True)
class ActivityContext:
    ai_access_allowed: bool
    activity_active: bool


def _named(exc: Exception, names: frozenset[str]) -> bool:
    return any(cls.__name__ in names for cls in type(exc).__mro__)


def _default(module: str, function: str) -> Callable[..., Any]:
    def call(*args: Any, **kwargs: Any) -> Any:
        return getattr(importlib.import_module(module), function)(*args, **kwargs)

    return call


class ParticipantsGateway:
    def __init__(self, identify_fn: Callable[[str], UUID] | None = None) -> None:
        self._identify = identify_fn or _default(
            "app.modules.participants.service", "identify_participant"
        )

    def identify(self, credential: str) -> UUID:
        try:
            return self._identify(credential)
        except Exception as exc:
            if _named(exc, frozenset({"InvalidCredential"})):
                raise Refusal(INVALID_CREDENTIAL) from exc
            raise TechnicalFailure("identification_failed") from exc


class RuntimeGateway:
    def __init__(self, context_fn: Callable[[Session, UUID, UUID], Any] | None = None) -> None:
        self._context = context_fn or _default(
            "app.modules.runtime.service", "get_activity_context"
        )

    def get_context(self, db: Session, participant_id: UUID, activity_id: UUID) -> ActivityContext:
        """`db` is the request's session, passed first as provider reads require (shared
        conventions, decision 9). The provider never commits, rolls back or closes it."""
        try:
            result = self._context(db, participant_id, activity_id)
            return ActivityContext(
                ai_access_allowed=bool(result.ai_access_allowed),
                activity_active=bool(result.activity_active),
            )
        except Exception as exc:
            if _named(exc, frozenset({"NotAssigned", "ActivityNotFound"})):
                raise Refusal(CHAT_UNAVAILABLE) from exc
            raise TechnicalFailure("context_failed") from exc
