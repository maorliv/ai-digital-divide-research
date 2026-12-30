"""U-2: request validation of the send route (design Validation, C1, LD-6; 5.1 to 5.4, 5.6, 7.2)."""

import uuid

import pytest
from pydantic import ValidationError

from app.modules.ai_interaction.schemas import MAX_CONTENT_LENGTH, SendMessageRequest

KEY = str(uuid.uuid4())


def _error_types(body: dict) -> list[str]:
    with pytest.raises(ValidationError) as caught:
        SendMessageRequest.model_validate(body)
    return [error["type"] for error in caught.value.errors()]


def test_content_at_the_limit_is_accepted_unchanged():
    content = "א" * MAX_CONTENT_LENGTH
    assert SendMessageRequest.model_validate({"request_key": KEY, "content": content}).content == (
        content
    )


def test_content_one_over_the_limit_is_rejected():
    content = "א" * (MAX_CONTENT_LENGTH + 1)
    assert _error_types({"request_key": KEY, "content": content}) == ["string_too_long"]


@pytest.mark.parametrize(
    "content",
    ["", " ", "\t\n\r ", "\u00a0", "\u2003\u2009", "\u3000", "\u2028\u2029", " \u00a0\n\u202f "],
    ids=[
        "empty",
        "space",
        "ascii-whitespace",
        "nbsp",
        "em-thin",
        "ideographic",
        "separators",
        "mix",
    ],
)
def test_blank_or_unicode_whitespace_content_is_rejected(content):
    assert _error_types({"request_key": KEY, "content": content}) == ["blank_content"]


@pytest.mark.parametrize(
    ("body", "expected"),
    [
        ({"content": "שלום"}, ["missing"]),
        ({"request_key": "not-a-uuid", "content": "שלום"}, ["uuid_parsing"]),
        ({"request_key": 7, "content": "שלום"}, ["uuid_type"]),
        ({"request_key": KEY, "content": 5}, ["string_type"]),
        ({"request_key": KEY, "content": ["שלום"]}, ["string_type"]),
        ({"request_key": KEY}, ["missing"]),
        (
            {"request_key": KEY, "content": "שלום", "participant_id": str(uuid.uuid4())},
            ["extra_forbidden"],
        ),
    ],
    ids=[
        "missing-key",
        "malformed-key",
        "wrong-type-key",
        "wrong-type-content",
        "list-content",
        "missing-content",
        "unknown-participant-id",
    ],
)
def test_malformed_requests_get_standard_types(body, expected):
    assert _error_types(body) == expected


@pytest.mark.parametrize(
    "content",
    [
        "  שלום, איך משווים בין חבילות?  ",
        "שורה ראשונה\nשורה שנייה\r\n\tשורה שלישית\n",
        "\u00a0רווח לא שביר בהתחלה",
        "e\u0301 and \ufb01 stay as typed",
    ],
)
def test_text_is_kept_exactly_as_supplied(content):
    assert SendMessageRequest.model_validate({"request_key": KEY, "content": content}).content == (
        content
    )


@pytest.mark.parametrize("content", ["מה מזג האוויר בפריז מחר?", "מי ניצח במשחק אתמול?"])
def test_content_unrelated_to_the_activity_is_accepted(content):
    request = SendMessageRequest.model_validate({"request_key": KEY, "content": content})
    assert request.content == content
    assert request.request_key == uuid.UUID(KEY)
