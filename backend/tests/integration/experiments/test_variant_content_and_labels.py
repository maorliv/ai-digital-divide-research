import logging
import uuid

import pytest
from sqlalchemy import text

from app.modules.experiments import service
from app.modules.experiments.errors import (
    DefinitionRefNotFound,
    StoredContentInvalid,
    TaskVariantNotFound,
)
from app.modules.experiments.schemas import DefinitionLabelsOut, TaskVariantContentOut
from tests.integration.experiments.conftest import (
    BASE,
    create_experiment,
    create_task,
    create_variant,
)
from tests.integration.experiments.test_assignment_preview import _setup
from tests.integration.experiments.test_get_execution_path import _freeze, _two_activity_path

ENTERED = "  Line one\n\nשורה שניה — <b>as entered</b>  "


def _with_content(client):
    experiment = create_experiment(client)
    task = create_task(client, experiment, description="researcher only")
    variant = create_variant(
        client,
        task,
        "v",
        instructions=ENTERED,
        scenario="scenario text",
        content={"task_type": "plain_text", "schema_version": 1, "source_materials": ENTERED},
    )
    return experiment, task, variant


def test_content_round_trips_text_exactly_and_has_no_other_keys(client, schema_session):
    experiment, _, variant = _with_content(client)
    ref = _freeze(schema_session, experiment)
    result = service.get_task_variant_content(schema_session, uuid.UUID(variant), ref)
    assert isinstance(result, TaskVariantContentOut)
    assert result.instructions == ENTERED
    assert result.scenario == "scenario text"
    assert result.content.source_materials == ENTERED
    assert result.content.task_type == "plain_text"
    assert result.content.schema_version == 1
    dumped = result.model_dump()
    assert set(dumped) == {"instructions", "scenario", "content"}
    assert set(dumped["content"]) == {"task_type", "schema_version", "source_materials"}
    assert "researcher only" not in str(dumped)


def test_scenario_and_source_materials_are_absent_when_not_entered(client, schema_session):
    experiment = create_experiment(client)
    variant = create_variant(client, create_task(client, experiment), "v", instructions="x")
    ref = _freeze(schema_session, experiment)
    result = service.get_task_variant_content(schema_session, uuid.UUID(variant), ref)
    assert result.scenario is None
    assert result.content.source_materials is None


def test_unknown_confirmation_and_other_experiment_references_are_rejected(client, schema_session):
    experiment, _, variant = _with_content(client)
    other, _, other_variant = _with_content(client)
    ref = _freeze(schema_session, experiment)
    other_ref = _freeze(schema_session, other)
    with pytest.raises(DefinitionRefNotFound):
        service.get_task_variant_content(schema_session, uuid.UUID(variant), uuid.uuid4())
    with pytest.raises(DefinitionRefNotFound):
        service.get_task_variant_content(
            schema_session,
            uuid.UUID(variant),
            f"{experiment}:1",  # type: ignore[arg-type]
        )
    # A variant outside the referenced definition is never returned.
    with pytest.raises(TaskVariantNotFound):
        service.get_task_variant_content(schema_session, uuid.UUID(other_variant), ref)
    with pytest.raises(TaskVariantNotFound):
        service.get_task_variant_content(schema_session, uuid.UUID(variant), other_ref)
    with pytest.raises(TaskVariantNotFound):
        service.get_task_variant_content(schema_session, uuid.uuid4(), ref)


def test_content_is_unchanged_after_a_failed_edit(client, schema_session):
    experiment, _, variant = _with_content(client)
    ref = _freeze(schema_session, experiment)
    before = service.get_task_variant_content(schema_session, uuid.UUID(variant), ref)
    edit = client.patch(f"{BASE}/variants/{variant}", json={"instructions": "changed"})
    assert edit.status_code == 409
    assert service.get_task_variant_content(schema_session, uuid.UUID(variant), ref) == before


def test_invalid_stored_content_raises_and_logs_ids_only(client, schema_session, caplog):
    experiment, _, variant = _with_content(client)
    ref = _freeze(schema_session, experiment)
    schema_session.execute(
        text("UPDATE task_variants SET content = CAST(:c AS jsonb) WHERE id = :i"),
        {
            "c": '{"task_type": "plain_text", "schema_version": 99, "x": "SECRET-TEXT"}',
            "i": variant,
        },
    )
    with caplog.at_level(logging.DEBUG):
        with pytest.raises(StoredContentInvalid):
            service.get_task_variant_content(schema_session, uuid.UUID(variant), ref)
    assert variant in caplog.text
    assert "SECRET-TEXT" not in caplog.text
    assert ENTERED.strip() not in caplog.text


def test_labels_return_only_known_ids_and_only_names(client, schema_session):
    experiment, complete, _, conditions = _setup(client)
    path = _two_activity_path(client, experiment, complete, conditions)
    detail = client.get(f"{BASE}/experiments/{experiment}").json()
    task_id = detail["tasks"][0]["id"]
    unknown = uuid.uuid4()
    result = service.get_definition_labels(
        schema_session,
        experiment_ids=[uuid.UUID(experiment), unknown],
        task_ids=[uuid.UUID(task_id)],
        variant_ids=[uuid.UUID(complete), unknown],
        condition_ids=[uuid.UUID(conditions["ai"])],
        path_ids=[uuid.UUID(path)],
    )
    assert isinstance(result, DefinitionLabelsOut)
    assert set(result.labels) == {
        uuid.UUID(i) for i in (experiment, task_id, complete, conditions["ai"], path)
    }
    assert unknown not in result.labels
    assert all(isinstance(v, str) for v in result.labels.values())
    assert result.labels[uuid.UUID(path)] == "p"


def test_labels_with_no_known_id_or_no_filter_are_empty(client, schema_session):
    assert service.get_definition_labels(schema_session).labels == {}
    assert service.get_definition_labels(schema_session, path_ids=[uuid.uuid4()]).labels == {}


def test_labels_under_a_reference_are_stable_and_scoped(client, schema_session):
    experiment, complete, _, conditions = _setup(client)
    path = _two_activity_path(client, experiment, complete, conditions)
    other, other_complete, _, _ = _setup(client)
    ref = _freeze(schema_session, experiment)
    ids = {
        "experiment_ids": [uuid.UUID(experiment), uuid.UUID(other)],
        "path_ids": [uuid.UUID(path)],
    }
    before = service.get_definition_labels(schema_session, definition_ref=ref, **ids)
    assert uuid.UUID(other) not in before.labels
    assert uuid.UUID(experiment) in before.labels
    edit = client.patch(f"{BASE}/experiments/{experiment}", json={"name": "renamed"})
    assert edit.status_code == 409
    assert service.get_definition_labels(schema_session, definition_ref=ref, **ids) == before
    with pytest.raises(DefinitionRefNotFound):
        service.get_definition_labels(schema_session, definition_ref=uuid.uuid4(), **ids)
