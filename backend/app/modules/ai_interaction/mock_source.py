"""The replaceable source of assistant replies (design: Mock Response Source, LD-7, 11.1).

The source is separate from authorization, conversation handling and persistence. It
receives only the current message text, has no access to the repository, the clock or the
network, and never substitutes content when it fails (11.2 to 11.6).
"""

import time
import unicodedata
from collections.abc import Callable
from dataclasses import dataclass
from typing import Protocol

from app.modules.ai_interaction.mock_scenarios import DEFAULT_REPLY, SCENARIOS, Scenario


@dataclass(frozen=True)
class MockRequest:
    content: str  # the current message only. No ids, no history, no task content.


@dataclass(frozen=True)
class MockResponse:
    content: str


class MockSourceError(Exception):
    """The source produced no reply. The caller reports a technical failure."""


class MockResponseSource(Protocol):
    def generate(self, request: MockRequest) -> MockResponse:
        """Return the reply for the current message. Raises MockSourceError."""
        ...


def _matching_form(text: str) -> str:
    # A copy for matching only. The stored content is never changed (7.2).
    return " ".join(unicodedata.normalize("NFKC", text).casefold().split())


class ScriptedMockSource:
    """Deterministic: the reply depends only on the current message text."""

    def __init__(
        self,
        scenarios: tuple[Scenario, ...] = SCENARIOS,
        default_reply: str = DEFAULT_REPLY,
        delay_ms: int = 0,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self._scenarios = scenarios
        self._default_reply = default_reply
        # Only to show the pending state in a demo (MOCK_RESPONSE_DELAY_MS). Default 0.
        self._delay_ms = delay_ms
        self._sleep = sleep

    def generate(self, request: MockRequest) -> MockResponse:
        try:
            if self._delay_ms > 0:
                self._sleep(self._delay_ms / 1000)
            return MockResponse(content=self._reply_for(request.content))
        except Exception as exc:
            raise MockSourceError("generation_failed") from exc

    def _reply_for(self, content: str) -> str:
        text = _matching_form(content)
        for scenario in self._scenarios:
            if any(trigger in text for trigger in scenario.triggers):
                return scenario.reply
        return self._default_reply
