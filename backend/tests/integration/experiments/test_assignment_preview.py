import uuid

import pytest
from sqlalchemy import text

from app.modules.experiments.assignment import check_path_assignable, get_assignment_preview
from app.modules.experiments.errors import ExperimentNotFound, PathNotFound
from app.modules.experiments.path_rules import (
    ACTIVITY_CONDITION_NOT_SELECTED,
    ACTIVITY_VARIANT_NOT_SELECTED,
    PATH_HAS_NO_ACTIVITIES,
    VARIANT_CONTENT_INCOMPLETE,
)
from tests.integration.experiments.conftest import (
    BASE,
    create_experiment,
    create_task,
    create_variant,
    freeze,
)


def _setup(client):
    experiment = create_experiment(client)
    task = create_task(client, experiment)
    complete = create_variant(client, task, "complete", instructions="instructions")
    incomplete = create_variant(client, task, "incomplete")
    detail = client.get(f"{BASE}/experiments/{experiment}").json()
    conditions = {c["key"]: c["id"] for c in detail["conditions"]}
    return experiment, complete, incomplete, conditions


def _path(client, experiment, name, activities):
    path = client.post(f"{BASE}/experiments/{experiment}/paths", json={"name": name}).json()["id"]
    response = client.put(f"{BASE}/paths/{path}", json={"name": name, "activities": activities})
    assert response.status_code == 200, response.text
    return path


def _stored(session, experiment):
    return session.execute(
        text("SELECT revision, updated_at, frozen_at FROM experiments WHERE id = :i"),
        {"i": experiment},
    ).one()


def _confirmation(session, experiment):
    return get_assignment_preview(session, experiment).confirmation


@pytest.mark.parametrize(
    ("activities", "code"),
    [
        ([], PATH_HAS_NO_ACTIVITIES),
        ([{}], ACTIVITY_VARIANT_NOT_SELECTED),
        ([{"task_variant_id": "V"}], ACTIVITY_CONDITION_NOT_SELECTED),
        ([{"task_variant_id": "I", "condition_id": "ai"}], VARIANT_CONTENT_INCOMPLETE),
    ],
)
def test_check_returns_one_reason_code_per_rule_and_is_repeatable(
    client, schema_session, activities, code
):
    experiment, complete, incomplete, conditions = _setup(client)
    ids = {"V": complete, "I": incomplete, "ai": conditions["ai"]}
    activities = [{k: ids.get(v, v) for k, v in a.items()} for a in activities]
    good = _path(
        client,
        experiment,
        "good",
        [{"task_variant_id": complete, "condition_id": conditions["no_ai"]}],
    )
    bad = _path(client, experiment, "bad", activities)
    first = check_path_assignable(schema_session, bad)
    assert (first.assignable, first.reason_code, first.experiment_id) == (False, code, None)
    assert check_path_assignable(schema_session, bad) == first
    ok = check_path_assignable(schema_session, good)
    assert (ok.assignable, ok.experiment_id, ok.reason_code) == (True, uuid.UUID(experiment), None)


def test_several_issues_give_exactly_one_code_by_precedence(client, schema_session):
    experiment, complete, incomplete, conditions = _setup(client)
    path = _path(client, experiment, "p", [{}, {"task_variant_id": incomplete}])
    result = check_path_assignable(schema_session, path)
    assert result.reason_code == ACTIVITY_VARIANT_NOT_SELECTED


def test_check_works_on_a_frozen_experiment_and_unknown_path_is_not_found(client, schema_session):
    experiment, complete, _, conditions = _setup(client)
    path = _path(
        client, experiment, "p", [{"task_variant_id": complete, "condition_id": conditions["ai"]}]
    )
    freeze(schema_session, experiment)
    assert check_path_assignable(schema_session, path).assignable is True
    with pytest.raises(PathNotFound):
        check_path_assignable(schema_session, str(uuid.uuid4()))


def test_preview_unknown_experiment_is_not_found(schema_session):
    with pytest.raises(ExperimentNotFound):
        get_assignment_preview(schema_session, str(uuid.uuid4()))


def test_preview_lists_every_issue_in_created_order_and_equals_the_researcher_report(
    client, schema_session
):
    experiment, complete, _, conditions = _setup(client)
    first = _path(client, experiment, "first", [{}, {"task_variant_id": complete}])
    second = _path(
        client,
        experiment,
        "second",
        [{"task_variant_id": complete, "condition_id": conditions["ai"]}],
    )
    preview = get_assignment_preview(schema_session, experiment)
    detail = client.get(f"{BASE}/experiments/{experiment}").json()
    assert preview.frozen is False
    # Same (created_at, id) order as the researcher detail; the fixed clock ties created_at.
    assert [str(p.path_id) for p in preview.paths] == [p["id"] for p in detail["paths"]]
    by_id = {str(p.path_id): p for p in preview.paths}
    assert (by_id[first].path_name, by_id[second].path_name) == ("first", "second")
    assert (by_id[first].assignable, by_id[second].assignable) == (False, True)
    for shown, reported in zip(preview.paths, detail["paths"], strict=True):
        assert shown.path_name == reported["name"]
        assert shown.model_dump(mode="json")["issues"] == reported["issues"]
        assert shown.assignable == reported["assignable"]
    assert len(by_id[first].issues) == 3


def test_preview_and_check_change_nothing_stored(client, schema_session):
    experiment, complete, _, conditions = _setup(client)
    path = _path(
        client, experiment, "p", [{"task_variant_id": complete, "condition_id": conditions["ai"]}]
    )
    before = _stored(schema_session, experiment)
    get_assignment_preview(schema_session, experiment)
    check_path_assignable(schema_session, path)
    assert _stored(schema_session, experiment) == before


def test_confirmation_is_experiment_and_revision_and_survives_a_freeze(client, schema_session):
    experiment, complete, _, conditions = _setup(client)
    _path(
        client, experiment, "p", [{"task_variant_id": complete, "condition_id": conditions["ai"]}]
    )
    revision = _stored(schema_session, experiment).revision
    preview = get_assignment_preview(schema_session, experiment)
    assert preview.confirmation == f"{experiment}:{revision}"
    freeze(schema_session, experiment)
    frozen = get_assignment_preview(schema_session, experiment)
    assert frozen.frozen is True
    assert frozen.confirmation == preview.confirmation


def test_rename_and_change_in_another_path_change_the_confirmation(client, schema_session):
    experiment, complete, _, conditions = _setup(client)
    selected = _path(
        client,
        experiment,
        "selected",
        [{"task_variant_id": complete, "condition_id": conditions["ai"]}],
    )
    other = _path(client, experiment, "other", [])
    seen = _confirmation(schema_session, experiment)
    response = client.put(
        f"{BASE}/paths/{other}",
        json={"name": "other", "activities": [{"task_variant_id": complete}]},
    )
    assert response.status_code == 200, response.text
    after_other = _confirmation(schema_session, experiment)
    assert after_other != seen
    paths = client.get(f"{BASE}/experiments/{experiment}").json()["paths"]
    version = next(p for p in paths if p["id"] == selected)
    response = client.put(
        f"{BASE}/paths/{selected}",
        json={
            "name": "renamed",
            "activities": [
                {
                    "activity_id": a["activity_id"],
                    "task_variant_id": a["task_variant_id"],
                    "condition_id": a["condition_id"],
                }
                for a in version["activities"]
            ],
        },
    )
    assert response.status_code == 200, response.text
    assert _confirmation(schema_session, experiment) != after_other
    preview = get_assignment_preview(schema_session, experiment)
    assert {p.path_name for p in preview.paths if str(p.path_id) == selected} == {"renamed"}
