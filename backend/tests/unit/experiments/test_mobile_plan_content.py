import pytest
from pydantic import ValidationError

from app.modules.experiments.schemas import VariantCreate, VariantUpdate
from app.modules.experiments.task_types import (
    COUNTRIES_MAX,
    COUNTRY_NAME_MAX,
    MARKETING_MAX,
    SHORT_MAX,
    TAB_MAX,
    TASK_TYPES,
    MobilePlanContent,
    PlainTextContent,
)


def _offer(**fields) -> dict:
    return {
        "company": "c",
        "plan_name": "p",
        "advertised_price": "1",
        "data_allowance": "2",
        **fields,
    }


def _content(**fields) -> dict:
    return {"task_type": "mobile_plan", "offers": [_offer(), _offer()], **fields}


def _types(exc: ValidationError) -> list[str]:
    return [e["type"] for e in exc.errors()]


def test_mobile_plan_is_registered_beside_plain_text():
    assert TASK_TYPES["mobile_plan"].content_model is MobilePlanContent
    assert TASK_TYPES["plain_text"].content_model is PlainTextContent


@pytest.mark.parametrize("count", [0, 1, 3])
def test_exactly_two_offers_are_required(count):
    with pytest.raises(ValidationError):
        MobilePlanContent.model_validate(_content(offers=[_offer()] * count))


def test_unknown_keys_are_rejected_at_every_level_including_a_search_field():
    for payload in (
        _content(search="x"),
        _content(offers=[_offer(filter="x"), _offer()]),
        _content(offers=[_offer(tabs={"search": "x"}), _offer()]),
        _content(offers=[_offer(tracking_id="x"), _offer()]),
    ):
        with pytest.raises(ValidationError) as caught:
            MobilePlanContent.model_validate(payload)
        assert "extra_forbidden" in _types(caught.value)


@pytest.mark.parametrize("country", ["", "   ", "\n\t"])
def test_blank_country_entries_are_rejected(country):
    payload = _content(offers=[_offer(tabs={"countries": ["Narnia", country]}), _offer()])
    with pytest.raises(ValidationError) as caught:
        MobilePlanContent.model_validate(payload)
    assert _types(caught.value) == ["blank_country"]


@pytest.mark.parametrize(
    ("field", "limit"),
    [
        ("company", SHORT_MAX),
        ("plan_name", SHORT_MAX),
        ("advertised_price", SHORT_MAX),
        ("data_allowance", SHORT_MAX),
        ("marketing_text", MARKETING_MAX),
    ],
)
def test_offer_text_length_boundary(field, limit):
    MobilePlanContent.model_validate(_content(offers=[_offer(**{field: "א" * limit}), _offer()]))
    with pytest.raises(ValidationError):
        MobilePlanContent.model_validate(
            _content(offers=[_offer(**{field: "א" * (limit + 1)}), _offer()])
        )


@pytest.mark.parametrize("tab", ["plan_details", "domestic_browsing", "clarifications"])
def test_tab_text_length_boundary(tab):
    ok = _content(offers=[_offer(tabs={tab: "x" * TAB_MAX}), _offer()])
    MobilePlanContent.model_validate(ok)
    with pytest.raises(ValidationError):
        MobilePlanContent.model_validate(
            _content(offers=[_offer(tabs={tab: "x" * (TAB_MAX + 1)}), _offer()])
        )


def test_country_count_and_name_length_boundaries():
    full = ["x"] * COUNTRIES_MAX
    MobilePlanContent.model_validate(_content(offers=[_offer(tabs={"countries": full}), _offer()]))
    with pytest.raises(ValidationError):
        MobilePlanContent.model_validate(
            _content(offers=[_offer(tabs={"countries": [*full, "x"]}), _offer()])
        )
    MobilePlanContent.model_validate(
        _content(offers=[_offer(tabs={"countries": ["x" * COUNTRY_NAME_MAX]}), _offer()])
    )
    with pytest.raises(ValidationError):
        MobilePlanContent.model_validate(
            _content(offers=[_offer(tabs={"countries": ["x" * (COUNTRY_NAME_MAX + 1)]}), _offer()])
        )


def test_hebrew_line_breaks_spaces_and_offer_order_are_kept_exactly():
    text = "  שלום world\r\nשורה שנייה\n  "
    payload = _content(
        offers=[
            _offer(company=text, tabs={"plan_details": text, "countries": [text]}),
            _offer(company="second"),
        ]
    )
    stored = MobilePlanContent.model_validate(payload).model_dump(mode="json")
    assert [o["company"] for o in stored["offers"]] == [text, "second"]
    assert stored["offers"][0]["tabs"]["plan_details"] == text
    assert stored["offers"][0]["tabs"]["countries"] == [text]


def test_content_is_picked_by_task_type_and_plain_text_stays_the_default():
    assert VariantCreate(name="v").content == PlainTextContent()
    assert VariantCreate(name="v", content={"source_materials": "s"}).content == PlainTextContent(
        source_materials="s"
    )
    assert isinstance(VariantCreate(name="v", content=_content()).content, MobilePlanContent)
    assert isinstance(VariantUpdate(content=_content()).content, MobilePlanContent)
    with pytest.raises(ValidationError) as caught:
        VariantCreate(name="v", content={"task_type": "nope"})
    assert _types(caught.value) == ["union_tag_invalid"]
