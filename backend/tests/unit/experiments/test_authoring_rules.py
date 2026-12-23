import pytest
from pydantic import ValidationError

from app.modules.experiments.authoring import name_key
from app.modules.experiments.schemas import (
    TaskCreate,
    TaskUpdate,
    VariantCreate,
    VariantUpdate,
)
from app.modules.experiments.task_types import (
    NAME_MAX,
    TASK_TYPES,
    PlainTextContent,
)


def _types(exc: ValidationError) -> list[tuple[str, tuple]]:
    return [(e["type"], e["loc"]) for e in exc.errors()]


def test_name_key_trims_casefolds_and_normalizes():
    assert name_key("  Task A ") == name_key("task a") == "task a"
    assert name_key("e\u0301") == name_key("\u00e9")
    assert name_key("Straße") == name_key("STRASSE")


def test_names_are_trimmed_and_blank_ones_rejected():
    assert TaskCreate(name="  משימה \n").name == "משימה"
    with pytest.raises(ValidationError) as caught:
        TaskCreate(name=" \t")
    assert _types(caught.value) == [("blank_name", ("name",))]


def test_name_boundary_counts_the_trimmed_text():
    assert TaskCreate(name=f" {'א' * NAME_MAX} ").name == "א" * NAME_MAX
    with pytest.raises(ValidationError) as caught:
        TaskCreate(name="א" * (NAME_MAX + 1))
    assert _types(caught.value) == [("string_too_long", ("name",))]


def test_patch_schemas_reject_null_and_unknown_keys():
    assert TaskUpdate().model_fields_set == set()
    for model, payload in (
        (TaskUpdate, {"name": None}),
        (TaskUpdate, {"description": None}),
        (VariantUpdate, {"content": None}),
        (VariantUpdate, {"instructions": None}),
        (TaskUpdate, {"task_type": "plain_text"}),
        (VariantUpdate, {"condition_id": "x"}),
    ):
        with pytest.raises(ValidationError):
            model(**payload)


@pytest.mark.parametrize("model", [TaskUpdate, VariantUpdate])
def test_patch_schema_fields_are_not_published_as_nullable(model):
    # Runtime rejects explicit null, so the OpenAPI schema must not advertise it.
    schema = model.model_json_schema()
    assert schema["properties"]
    assert not schema.get("required")
    for name, prop in schema["properties"].items():
        assert "null" not in str(prop), name
        assert "default" not in prop, name


def test_plain_text_content_forbids_unknown_keys_and_other_types():
    assert VariantCreate(name="v").content == PlainTextContent()
    with pytest.raises(ValidationError):
        PlainTextContent(tracking="x")
    with pytest.raises(ValidationError):
        PlainTextContent(task_type="mobile_plan")


def test_plain_text_registry_entry_reports_missing_instructions():
    missing = TASK_TYPES["plain_text"].missing_fields
    content = PlainTextContent()
    assert missing("  \n", None, content) == ["instructions"]
    assert missing("טקסט", None, content) == []
    assert missing("טקסט", "", content) == []  # scenario and source materials are optional
