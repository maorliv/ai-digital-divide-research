from sqlalchemy import text

from tests.integration.experiments.conftest import (
    BASE,
    create_experiment,
    create_task,
    create_variant,
)


def _offer(**fields) -> dict:
    return {
        "company": "c",
        "plan_name": "p",
        "advertised_price": "1",
        "data_allowance": "2",
        **fields,
    }


def _plan(**fields) -> dict:
    return {"task_type": "mobile_plan", "offers": [_offer(), _offer(company="d")], **fields}


def _error(response) -> tuple[str, list]:
    assert response.status_code == 422, response.text
    (error,) = response.json()["detail"]
    return error["type"], error["loc"]


def test_a_mobile_plan_variant_is_saved_and_returned_in_stored_order(client):
    experiment_id = create_experiment(client)
    task_id = create_task(client, experiment_id, task_type="mobile_plan")
    text_value = "שלום world\r\nשורה\n  "
    content = _plan(
        offers=[
            _offer(company="second-in-name", tabs={"plan_details": text_value}),
            _offer(company="a"),
        ]
    )
    variant_id = create_variant(client, task_id, content=content)
    (task,) = client.get(f"{BASE}/experiments/{experiment_id}").json()["tasks"]
    (variant,) = task["variants"]
    assert variant["id"] == variant_id
    assert variant["content"]["schema_version"] == 1
    assert [o["company"] for o in variant["content"]["offers"]] == ["second-in-name", "a"]
    assert variant["content"]["offers"][0]["tabs"]["plan_details"] == text_value


def test_wrong_shape_is_a_422_and_stores_nothing(client, schema_session):
    task_id = create_task(client, create_experiment(client), task_type="mobile_plan")
    one_offer = _plan(offers=[_offer()])
    assert (
        _error(
            client.post(
                f"{BASE}/tasks/{task_id}/variants", json={"name": "x", "content": one_offer}
            )
        )[0]
        == "too_short"
    )
    unknown = _plan(search="x")
    assert (
        _error(
            client.post(f"{BASE}/tasks/{task_id}/variants", json={"name": "x", "content": unknown})
        )[0]
        == "extra_forbidden"
    )
    blank = _plan(offers=[_offer(tabs={"countries": [" "]}), _offer()])
    assert (
        _error(
            client.post(f"{BASE}/tasks/{task_id}/variants", json={"name": "x", "content": blank})
        )[0]
        == "blank_country"
    )
    count = schema_session.execute(text("SELECT count(*) FROM task_variants")).scalar_one()
    assert count == 0


def test_content_of_another_type_than_the_task_is_a_422(client):
    experiment_id = create_experiment(client)
    plain_task = create_task(client, experiment_id, "plain")
    plan_task = create_task(client, experiment_id, "plan", task_type="mobile_plan")
    response = client.post(
        f"{BASE}/tasks/{plain_task}/variants", json={"name": "x", "content": _plan()}
    )
    assert _error(response) == ("task_type_mismatch", ["body", "content", "task_type"])
    plain = {"task_type": "plain_text"}
    response = client.post(
        f"{BASE}/tasks/{plan_task}/variants", json={"name": "x", "content": plain}
    )
    assert _error(response) == ("task_type_mismatch", ["body", "content", "task_type"])
    variant_id = create_variant(client, plan_task, content=_plan())
    response = client.patch(f"{BASE}/variants/{variant_id}", json={"content": plain})
    assert _error(response) == ("task_type_mismatch", ["body", "content", "task_type"])
