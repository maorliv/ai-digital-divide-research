"""U-3: the scripted mock source (design: Mock Response Source, LD-7; 4.6, 4.7, 11.1 to 11.7)."""

import ast
import dataclasses
import inspect
from pathlib import Path

import pytest

from app.modules.ai_interaction.mock_scenarios import DEFAULT_REPLY, REDIRECT_RESPONSE, SCENARIOS
from app.modules.ai_interaction.mock_source import (
    MockRequest,
    MockResponse,
    MockResponseSource,
    MockSourceError,
    ScriptedMockSource,
)

MODULE = Path(__file__).resolve().parents[3] / "app" / "modules" / "ai_interaction"

SCENARIO_BY_NAME = {scenario.name: scenario for scenario in SCENARIOS}


def _reply(content: str, source: MockResponseSource | None = None) -> str:
    return (source or ScriptedMockSource()).generate(MockRequest(content=content)).content


@pytest.mark.parametrize(
    ("message", "scenario"),
    [
        ("איזו חבילה הכי משתלמת לי?", "plans_compare"),
        ("מה המחיר של 20 גיגה?", "plans_compare"),
        ("איך לכתוב קורות חיים?", "cv_experience"),
        ("How do I describe my experience in a CV?", "cv_experience"),
        ("אילו כישורים מעסיקים מחפשים היום?", "skills_market"),
    ],
)
def test_related_and_indirectly_related_messages_get_their_reply(message, scenario):
    expected = SCENARIO_BY_NAME[scenario]
    assert expected.kind in {"directly_related", "indirectly_related"}
    assert _reply(message) == expected.reply
    assert _reply(message) != REDIRECT_RESPONSE


@pytest.mark.parametrize(
    "message",
    ["מה מזג האוויר בפריז מחר?", "What is the WEATHER in Tokyo?", "מי ניצח במשחק כדורגל אתמול?"],
)
def test_clearly_unrelated_message_gets_the_fixed_redirect(message):
    assert _reply(message) == REDIRECT_RESPONSE


@pytest.mark.parametrize("message", ["שלום", "מה דעתך?", "Hello there", "12345"])
def test_unmatched_message_gets_the_neutral_reply_never_the_redirect(message):
    assert _reply(message) == DEFAULT_REPLY
    assert DEFAULT_REPLY != REDIRECT_RESPONSE


def test_redirect_only_for_scenarios_designated_unrelated():
    unrelated = [s for s in SCENARIOS if s.kind == "clearly_unrelated"]
    assert {s.name for s in unrelated} == {"unrelated_weather", "unrelated_sports"}
    for scenario in SCENARIOS:
        assert (scenario.reply == REDIRECT_RESPONSE) == (scenario.kind == "clearly_unrelated")
        for trigger in scenario.triggers:
            assert (_reply(trigger) == REDIRECT_RESPONSE) == (scenario.kind == "clearly_unrelated")


def test_related_designation_wins_over_an_unrelated_trigger():
    # A message that a related scenario designates never gets the redirect (4.7).
    assert _reply("כמה עולה חבילה עם גלישה לחו״ל, וגם מה מזג האוויר שם?") == (
        SCENARIO_BY_NAME["plans_compare"].reply
    )


def test_matching_uses_a_normalized_copy_and_leaves_the_request_unchanged():
    content = "  מה   ה-PRICE\nשל החבילה?  "
    request = MockRequest(content=content)
    response = ScriptedMockSource().generate(request)
    assert response.content == SCENARIO_BY_NAME["plans_compare"].reply
    assert request.content == content
    # Full-width Latin letters normalize to the trigger under NFKC.
    assert _reply("ｗｅａｔｈｅｒ") == REDIRECT_RESPONSE


def test_reply_is_deterministic_and_independent_of_earlier_messages():
    messages = ["איזו חבילה?", "מזג האוויר?", "שלום", "כישורים"]
    first = [_reply(m) for m in messages]
    source = ScriptedMockSource()
    for _ in range(3):
        assert [_reply(m, source) for m in reversed(messages)] == list(reversed(first))
    assert [_reply(m, ScriptedMockSource()) for m in messages] == first


def test_input_is_limited_to_the_message_text():
    assert [f.name for f in dataclasses.fields(MockRequest)] == ["content"]
    assert [f.name for f in dataclasses.fields(MockResponse)] == ["content"]
    assert list(inspect.signature(ScriptedMockSource.generate).parameters) == ["self", "request"]
    assert list(inspect.signature(MockResponseSource.generate).parameters) == ["self", "request"]


def test_source_imports_no_network_client_repository_or_clock():
    allowed = {
        "time",
        "unicodedata",
        "collections.abc",
        "dataclasses",
        "typing",
        "app.modules.ai_interaction.mock_scenarios",
    }
    for name in ("mock_source.py", "mock_scenarios.py"):
        tree = ast.parse((MODULE / name).read_text(encoding="utf-8"))
        imported = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imported.update(alias.name for alias in node.names)
            elif isinstance(node, ast.ImportFrom):
                imported.add(node.module or "")
        assert imported <= allowed, (name, imported - allowed)


def test_failing_source_raises_a_source_error_and_substitutes_nothing():
    def broken_sleep(_seconds):
        raise OSError("interrupted")

    source = ScriptedMockSource(delay_ms=10, sleep=broken_sleep)
    with pytest.raises(MockSourceError):
        source.generate(MockRequest(content="איזו חבילה הכי משתלמת?"))


def test_no_delay_by_default_and_the_configured_delay_is_applied():
    slept: list[float] = []
    _reply("שלום", ScriptedMockSource(sleep=slept.append))
    assert slept == []
    _reply("שלום", ScriptedMockSource(delay_ms=1500, sleep=slept.append))
    assert slept == [1.5]
