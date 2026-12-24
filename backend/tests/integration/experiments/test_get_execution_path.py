import uuid

import pytest
from sqlalchemy import text

from app.modules.experiments import service
from app.modules.experiments.errors import (
    DefinitionRefNotFound,
    PathNotFound,
)
from app.modules.experiments.schemas import ExecutionPathOut
from tests.integration.experiments.conftest import BASE
from tests.integration.experiments.test_assignment_preview import _path, _setup


def _freeze(session, experiment) -> uuid.UUID:
    session.execute(
        text("UPDATE experiments SET frozen_at = now(), definition_ref = :r WHERE id = :i"),
        {"r": str(uuid.uuid4()), "i": experiment},
    )
    session.commit()
    return session.execute(
        text("SELECT definition_ref FROM experiments WHERE id = :i"), {"i": experiment}
    ).scalar_one()


def _two_activity_path(client, experiment, complete, conditions):
    return _path(
        client,
        experiment,
        "p",
        [
            {"task_variant_id": complete, "condition_id": conditions["no_ai"]},
            {"task_variant_id": complete, "condition_id": conditions["ai"]},
        ],
    )


def test_returns_ordered_activities_with_flag_from_the_condition(client, schema_session):
    experiment, complete, _, conditions = _setup(client)
    path = _two_activity_path(client, experiment, complete, conditions)
    ref = _freeze(schema_session, experiment)
    result = service.get_execution_path(schema_session, uuid.UUID(path), ref)
    assert isinstance(result, ExecutionPathOut)
    assert result.experiment_id == uuid.UUID(experiment)
    assert [a.position for a in result.activities] == [1, 2]
    assert [a.ai_access_allowed for a in result.activities] == [False, True]
    assert [a.condition_id for a in result.activities] == [
        uuid.UUID(conditions["no_ai"]),
        uuid.UUID(conditions["ai"]),
    ]
    assert all(a.task_variant_id == uuid.UUID(complete) for a in result.activities)
    detail = client.get(f"{BASE}/experiments/{experiment}").json()
    assert {str(a.task_id) for a in result.activities} == {detail["tasks"][0]["id"]}


def test_result_is_unchanged_after_a_failed_edit_and_reads_write_nothing(client, schema_session):
    experiment, complete, _, conditions = _setup(client)
    path = _two_activity_path(client, experiment, complete, conditions)
    ref = _freeze(schema_session, experiment)
    before = service.get_execution_path(schema_session, uuid.UUID(path), ref)
    stored = schema_session.execute(
        text("SELECT revision, updated_at FROM experiments WHERE id = :i"), {"i": experiment}
    ).one()
    edit = client.put(f"{BASE}/paths/{path}", json={"name": "other", "activities": []})
    assert edit.status_code == 409
    assert service.get_execution_path(schema_session, uuid.UUID(path), ref) == before
    assert (
        schema_session.execute(
            text("SELECT revision, updated_at FROM experiments WHERE id = :i"), {"i": experiment}
        ).one()
        == stored
    )


def test_unknown_path_raises_path_not_found(client, schema_session):
    with pytest.raises(PathNotFound):
        service.get_execution_path(schema_session, uuid.uuid4(), uuid.uuid4())


def test_unknown_unfrozen_and_confirmation_references_are_rejected(client, schema_session):
    experiment, complete, _, conditions = _setup(client)
    path = _two_activity_path(client, experiment, complete, conditions)
    path_id = uuid.UUID(path)
    with pytest.raises(DefinitionRefNotFound):
        service.get_execution_path(schema_session, path_id, uuid.uuid4())
    confirmation = service.get_assignment_preview(
        schema_session, uuid.UUID(experiment)
    ).confirmation
    with pytest.raises(DefinitionRefNotFound):
        service.get_execution_path(schema_session, path_id, confirmation)  # type: ignore[arg-type]
    ref = _freeze(schema_session, experiment)
    with pytest.raises(DefinitionRefNotFound):
        service.get_execution_path(schema_session, path_id, confirmation)  # type: ignore[arg-type]
    assert service.get_execution_path(schema_session, path_id, ref).activities


def test_reference_of_another_experiment_is_rejected(client, schema_session):
    first, complete, _, conditions = _setup(client)
    path = _two_activity_path(client, first, complete, conditions)
    second, complete2, _, conditions2 = _setup(client)
    _two_activity_path(client, second, complete2, conditions2)
    _freeze(schema_session, first)
    other_ref = _freeze(schema_session, second)
    with pytest.raises(DefinitionRefNotFound):
        service.get_execution_path(schema_session, uuid.UUID(path), other_ref)
