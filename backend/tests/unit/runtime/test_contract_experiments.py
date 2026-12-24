"""Consumed contract `experiment-definition-access.md`: DTO fields, error names and the behavior
of the fake, so the fake cannot drift from the contract."""

import inspect
import uuid

import pytest

from app.modules.runtime import gateways
from app.modules.runtime.gateways import (
    DefinitionRefNotFound,
    ExecutionPath,
    ExperimentsGateway,
    PathActivity,
    PathNotFound,
    TaskContent,
    TaskVariantContent,
    TaskVariantNotFound,
)
from tests.fakes.experiments import FakeExperiments

# The fake ignores the session; reads still take it first (shared-conventions.md, decision 9).
NO_DB = None


def _path() -> ExecutionPath:
    return ExecutionPath(
        experiment_id=uuid.uuid4(),
        activities=(
            PathActivity(
                activity_id=uuid.uuid4(),
                position=1,
                task_id=uuid.uuid4(),
                task_variant_id=uuid.uuid4(),
                condition_id=uuid.uuid4(),
                ai_access_allowed=True,
            ),
        ),
    )


def _content() -> TaskVariantContent:
    return TaskVariantContent(
        instructions="Synthetic instructions",
        content=TaskContent(task_type="plain_text", schema_version=1, source_materials="Text"),
    )


@pytest.mark.parametrize(
    ("dto", "fields"),
    [
        (ExecutionPath, {"experiment_id", "activities"}),
        (
            PathActivity,
            {
                "activity_id",
                "position",
                "task_id",
                "task_variant_id",
                "condition_id",
                "ai_access_allowed",
            },
        ),
        (TaskVariantContent, {"instructions", "scenario", "content"}),
        (TaskContent, {"task_type", "schema_version"}),
    ],
)
def test_dto_fields_match_the_contract(dto, fields):
    assert set(dto.model_fields) == fields


def test_scenario_is_optional_and_absent_by_default():
    assert _content().scenario is None


def test_typed_content_passes_unknown_fields_through_unchanged():
    content = _content().content
    assert content.model_dump() == {
        "task_type": "plain_text",
        "schema_version": 1,
        "source_materials": "Text",
    }


@pytest.mark.parametrize("name", ["PathNotFound", "DefinitionRefNotFound", "TaskVariantNotFound"])
def test_named_errors_exist(name):
    error = getattr(gateways, name)
    assert issubclass(error, Exception)
    assert error.__name__ == name


def test_fake_has_the_gateway_signatures():
    fake = FakeExperiments()
    assert isinstance(fake, ExperimentsGateway)
    for name, member in inspect.getmembers(ExperimentsGateway, inspect.isfunction):
        if name.startswith("_"):
            continue
        assert inspect.signature(getattr(FakeExperiments, name)) == inspect.signature(member)


def test_execution_path_is_returned_for_its_reference():
    fake = FakeExperiments()
    path_id, ref, path = uuid.uuid4(), uuid.uuid4(), _path()
    fake.add_path(path_id, ref, path)

    assert fake.get_execution_path(NO_DB, path_id, ref) == path


def test_unknown_path_raises_path_not_found():
    with pytest.raises(PathNotFound):
        FakeExperiments().get_execution_path(NO_DB, uuid.uuid4(), uuid.uuid4())


def test_known_path_under_an_unknown_reference_raises_definition_ref_not_found():
    fake = FakeExperiments()
    path_id = uuid.uuid4()
    fake.add_path(path_id, uuid.uuid4(), _path())

    with pytest.raises(DefinitionRefNotFound):
        fake.get_execution_path(NO_DB, path_id, uuid.uuid4())


def test_content_is_returned_for_its_variant_and_reference():
    fake = FakeExperiments()
    variant_id, ref, content = uuid.uuid4(), uuid.uuid4(), _content()
    fake.add_content(variant_id, ref, content)

    assert fake.get_task_variant_content(NO_DB, variant_id, ref) == content


def test_content_under_an_unknown_reference_raises_definition_ref_not_found():
    with pytest.raises(DefinitionRefNotFound):
        FakeExperiments().get_task_variant_content(NO_DB, uuid.uuid4(), uuid.uuid4())


def test_variant_outside_the_reference_raises_task_variant_not_found():
    fake = FakeExperiments()
    ref = uuid.uuid4()
    fake.add_content(uuid.uuid4(), ref, _content())

    with pytest.raises(TaskVariantNotFound):
        fake.get_task_variant_content(NO_DB, uuid.uuid4(), ref)
