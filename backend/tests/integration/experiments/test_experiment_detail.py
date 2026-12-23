from app.modules.experiments import definition
from app.modules.experiments.errors import ExperimentBusy
from app.modules.experiments.path_rules import PATH_HAS_NO_ACTIVITIES
from tests.integration.experiments.conftest import (
    BASE,
    create_experiment,
    create_task,
    create_variant,
)


def _conditions(client, experiment_id: str) -> dict[str, str]:
    detail = client.get(f"{BASE}/experiments/{experiment_id}").json()
    return {c["key"]: c["id"] for c in detail["conditions"]}


def _new_path(client, experiment_id: str, name: str) -> str:
    response = client.post(f"{BASE}/experiments/{experiment_id}/paths", json={"name": name})
    assert response.status_code == 201, response.text
    return response.json()["id"]


def test_a_draft_with_no_paths_is_viewable(client):
    experiment = create_experiment(client)
    response = client.get(f"{BASE}/experiments/{experiment}")
    assert response.status_code == 200
    body = response.json()
    assert body["paths"] == []
    assert body["summary"] == {"path_count": 0, "assignable_path_count": 0}


def test_detail_carries_each_path_report_equal_to_the_path_save_report(client):
    experiment = create_experiment(client)
    task = create_task(client, experiment)
    variant = create_variant(client, task, "A", instructions="instructions")
    conditions = _conditions(client, experiment)
    full = _new_path(client, experiment, "full")
    empty = _new_path(client, experiment, "empty")
    saved = client.put(
        f"{BASE}/paths/{full}",
        json={
            "name": "full",
            "activities": [
                {"task_variant_id": variant, "condition_id": conditions["ai"]},
                {"task_variant_id": variant, "condition_id": conditions["no_ai"]},
            ],
        },
    ).json()
    detail = client.get(f"{BASE}/experiments/{experiment}").json()
    by_id = {p["id"]: p for p in detail["paths"]}
    assert by_id[full] == saved
    assert [a["position"] for a in by_id[full]["activities"]] == [1, 2]
    assert by_id[full]["assignable"] is True
    assert by_id[empty]["assignable"] is False
    assert [i["code"] for i in by_id[empty]["issues"]] == [PATH_HAS_NO_ACTIVITIES]
    assert detail["summary"] == {"path_count": 2, "assignable_path_count": 1}


def test_detail_never_returns_definition_ref_or_confirmation(client):
    experiment = create_experiment(client)
    text = client.get(f"{BASE}/experiments/{experiment}").text
    assert "definition_ref" not in text
    assert "confirmation" not in text


def test_unknown_experiment_gives_the_named_not_found_error(client):
    response = client.get(f"{BASE}/experiments/00000000-0000-0000-0000-000000000000")
    assert response.status_code == 404
    assert response.json() == {"detail": {"code": "EXPERIMENT_NOT_FOUND"}}


def test_busy_read_is_a_409_with_no_partial_body(client, monkeypatch):
    experiment = create_experiment(client)

    def busy(*args, **kwargs):
        raise ExperimentBusy

    monkeypatch.setattr(definition, "_read_row", busy)
    response = client.get(f"{BASE}/experiments/{experiment}")
    assert response.status_code == 409
    assert response.json() == {"detail": {"code": "EXPERIMENT_BUSY"}}
