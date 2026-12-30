"""U-7: turn construction (design Chat turn, LD-3, LD-9)."""

from datetime import UTC, datetime, timedelta

import pytest

from app.modules.ai_interaction.errors import TechnicalFailure
from app.modules.ai_interaction.service import build_turn

RECEIVED = datetime(2026, 1, 1, 12, 0, tzinfo=UTC)
RESPONDED = RECEIVED + timedelta(milliseconds=350)


@pytest.mark.parametrize("first", [1, 3, 17])
def test_participant_row_is_odd_and_its_answer_follows(first):
    turn = build_turn(first, "  שאלה\n", "תשובה", RECEIVED, RESPONDED)
    assert (turn.participant.sequence, turn.assistant.sequence) == (first, first + 1)
    assert (turn.participant.sender, turn.assistant.sender) == ("participant", "assistant")
    assert (turn.participant.content, turn.assistant.content) == ("  שאלה\n", "תשובה")
    assert turn.participant.interaction_id != turn.assistant.interaction_id


def test_receipt_time_on_the_message_and_response_time_on_the_answer():
    turn = build_turn(1, "שאלה", "תשובה", RECEIVED, RESPONDED)
    assert turn.participant.created_at == RECEIVED
    assert turn.assistant.created_at == RESPONDED
    assert turn.participant.created_at <= turn.assistant.created_at


@pytest.mark.parametrize("first", [0, 2, 4, -1])
def test_an_incomplete_conversation_is_a_technical_failure_never_a_shifted_turn(first):
    with pytest.raises(TechnicalFailure) as failure:
        build_turn(first, "שאלה", "תשובה", RECEIVED, RESPONDED)
    assert failure.value.reason == "incomplete_turn"
