import pytest
from fastapi.routing import APIRoute
from sqlalchemy import text

from app.core.routing import researcher_router
from app.main import app
from app.modules.experiments.task_types import (
    DESCRIPTION_MAX,
    INSTRUCTIONS_MAX,
    NAME_MAX,
    SCENARIO_MAX,
    SOURCE_MAX,
)
from tests.integration.experiments.conftest import (
    BASE,
    create_experiment,
    create_task,
    create_variant,
)


def _count(session, table: str) -> int:
    return session.execute(text(f"SELECT count(*) FROM {table}")).scalar_one()


def _only_error(response) -> tuple[str, list]:
    assert response.status_code == 422, response.text
    (error,) = response.json()["detail"]
    return error["type"], error["loc"]


def test_list_is_empty_then_has_the_first_experiment(client):
    assert client.get(f"{BASE}/experiments").json() == []
    experiment_id = create_experiment(client, "  ניסוי ראשון  ")
    (item,) = client.get(f"{BASE}/experiments").json()
    assert item["id"] == experiment_id
    assert item["name"] == "ניסוי ראשון"
    assert item["frozen"] is False


def test_list_order_is_deterministic(client, clock):
    from datetime import timedelta

    first = create_experiment(client, "ב")
    clock.set(clock.now() + timedelta(seconds=1))
    second = create_experiment(client, "א")
    assert [e["id"] for e in client.get(f"{BASE}/experiments").json()] == [first, second]


def test_creation_makes_exactly_the_two_conditions(client):
    experiment_id = create_experiment(client)
    conditions = client.get(f"{BASE}/experiments/{experiment_id}").json()["conditions"]
    assert {(c["key"], c["ai_access_allowed"]) for c in conditions} == {
        ("ai", True),
        ("no_ai", False),
    }
    assert all(c["display_name"].strip() for c in conditions)


def test_a_draft_experiment_without_tasks_is_valid(client):
    experiment_id = create_experiment(client)
    detail = client.get(f"{BASE}/experiments/{experiment_id}").json()
    assert detail["tasks"] == []
    assert set(detail) == {
        "id",
        "name",
        "frozen",
        "updated_at",
        "conditions",
        "tasks",
        "paths",
        "summary",
    }


@pytest.mark.parametrize("name", ["", "   ", "\n\t "])
def test_blank_names_are_rejected_with_a_field_error_and_nothing_persists(
    client, schema_session, name
):
    assert _only_error(client.post(f"{BASE}/experiments", json={"name": name})) == (
        "blank_name",
        ["body", "name"],
    )
    experiment_id = create_experiment(client)
    task_id = create_task(client, experiment_id)
    before = _count(schema_session, "tasks"), _count(schema_session, "task_variants")
    for response in (
        client.post(f"{BASE}/experiments/{experiment_id}/tasks", json={"name": name}),
        client.post(f"{BASE}/tasks/{task_id}/variants", json={"name": name}),
        client.patch(f"{BASE}/experiments/{experiment_id}", json={"name": name}),
        client.patch(f"{BASE}/tasks/{task_id}", json={"name": name}),
    ):
        assert _only_error(response) == ("blank_name", ["body", "name"])
    assert (_count(schema_session, "tasks"), _count(schema_session, "task_variants")) == before


def test_missing_experiment_is_a_404_with_a_code(client):
    missing = "00000000-0000-4000-8000-000000000000"
    for method, url, body in (
        ("get", f"/experiments/{missing}", None),
        ("patch", f"/experiments/{missing}", {"name": "x"}),
        ("post", f"/experiments/{missing}/tasks", {"name": "x"}),
    ):
        response = getattr(client, method)(BASE + url, **({"json": body} if body else {}))
        assert (response.status_code, response.json()) == (
            404,
            {"detail": {"code": "EXPERIMENT_NOT_FOUND"}},
        )
    assert client.patch(f"{BASE}/tasks/{missing}", json={"name": "x"}).json() == {
        "detail": {"code": "TASK_NOT_FOUND"}
    }
    assert client.patch(f"{BASE}/variants/{missing}", json={"name": "x"}).json() == {
        "detail": {"code": "TASK_VARIANT_NOT_FOUND"}
    }
    assert client.post(f"{BASE}/tasks/{missing}/variants", json={"name": "x"}).json() == {
        "detail": {"code": "TASK_NOT_FOUND"}
    }


def test_the_router_has_no_duplicate_or_delete_route():
    # Authoring routes only: the participants module owns the unassign route (Spec 02).
    routes = [
        r
        for r in researcher_router.routes
        if isinstance(r, APIRoute) and "/participants/" not in r.path
    ]
    assert not [r for r in routes if "DELETE" in r.methods]
    assert not [r for r in routes if "duplicate" in r.path]


def test_rename_bumps_revision_and_updated_at_from_the_clock(client, schema_session, clock):
    from datetime import timedelta

    experiment_id = create_experiment(client)
    clock.set(clock.now() + timedelta(hours=1))
    response = client.patch(f"{BASE}/experiments/{experiment_id}", json={"name": "שם חדש"})
    assert response.status_code == 200
    assert response.json()["name"] == "שם חדש"
    revision, updated_at, frozen_at, ref = schema_session.execute(
        text("SELECT revision, updated_at, frozen_at, definition_ref FROM experiments")
    ).one()
    assert (revision, updated_at, frozen_at, ref) == (2, clock.now(), None, None)


def test_task_names_that_differ_in_case_or_whitespace_are_duplicates(client):
    experiment_id = create_experiment(client)
    create_task(client, experiment_id, "Task A")
    for name in ("task a", "  TASK A  ", "TASK a"):
        response = client.post(f"{BASE}/experiments/{experiment_id}/tasks", json={"name": name})
        assert _only_error(response) == ("duplicate_name", ["body", "name"])
    other = create_task(client, experiment_id, "Task B")
    response = client.patch(f"{BASE}/tasks/{other}", json={"name": " task a"})
    assert _only_error(response) == ("duplicate_name", ["body", "name"])


def test_the_same_task_name_is_allowed_in_another_experiment(client):
    create_task(client, create_experiment(client, "א"), "משימה")
    create_task(client, create_experiment(client, "ב"), "משימה")


def test_task_type_is_fixed_at_creation(client):
    task_id = create_task(client, create_experiment(client), task_type="plain_text")
    response = client.patch(f"{BASE}/tasks/{task_id}", json={"task_type": "mobile_plan"})
    assert _only_error(response)[0] == "extra_forbidden"
    experiment_id = create_experiment(client, "אחר")
    response = client.post(
        f"{BASE}/experiments/{experiment_id}/tasks", json={"name": "x", "task_type": "nope"}
    )
    assert _only_error(response) == ("unknown_task_type", ["body", "task_type"])


def test_task_description_is_stored_apart_from_variant_content(client):
    experiment_id = create_experiment(client)
    task_id = create_task(client, experiment_id, description="הערת חוקר")
    create_variant(client, task_id, instructions="הוראות")
    (task,) = client.get(f"{BASE}/experiments/{experiment_id}").json()["tasks"]
    assert task["description"] == "הערת חוקר"
    (variant,) = task["variants"]
    assert "הערת חוקר" not in str(variant)
    assert "description" not in variant


def test_variant_text_round_trips_exactly(client):
    experiment_id = create_experiment(client)
    task_id = create_task(client, experiment_id)
    text_value = "שלום world עברית English\r\nשורה שנייה\n<b>x</b> &amp; \"q\" 's' {{y}}  \n  "
    variant_id = create_variant(
        client,
        task_id,
        instructions=text_value,
        scenario=text_value + "2",
        content={"source_materials": text_value + "3"},
    )
    patched = client.patch(f"{BASE}/variants/{variant_id}", json={"instructions": text_value})
    assert patched.status_code == 200
    (task,) = client.get(f"{BASE}/experiments/{experiment_id}").json()["tasks"]
    (variant,) = task["variants"]
    assert variant["instructions"] == text_value
    assert variant["scenario"] == text_value + "2"
    assert variant["content"] == {
        "task_type": "plain_text",
        "schema_version": 1,
        "source_materials": text_value + "3",
    }
    assert variant["missing_fields"] == []


def test_blank_instructions_are_a_draft_that_names_the_missing_field(client):
    task_id = create_task(client, create_experiment(client))
    response = client.post(
        f"{BASE}/tasks/{task_id}/variants", json={"name": "טיוטה", "instructions": "  \n "}
    )
    assert response.status_code == 201
    assert response.json()["missing_fields"] == ["instructions"]
    assert response.json()["scenario"] == ""
    assert response.json()["content"]["source_materials"] is None


def test_variant_has_no_condition_response_type_upload_or_time_limit(client):
    task_id = create_task(client, create_experiment(client))
    variant = client.post(f"{BASE}/tasks/{task_id}/variants", json={"name": "ג"}).json()
    assert not {"condition", "condition_id", "response_type", "time_limit_ms"} & set(variant)
    for key in ("condition_id", "response_type", "file_upload", "time_limit_ms"):
        response = client.post(f"{BASE}/tasks/{task_id}/variants", json={"name": "ד", key: 1})
        assert _only_error(response)[0] == "extra_forbidden"


def test_unknown_content_keys_and_wrong_content_type_are_rejected(client, schema_session):
    experiment_id = create_experiment(client)
    task_id = create_task(client, experiment_id)
    response = client.post(
        f"{BASE}/tasks/{task_id}/variants", json={"name": "x", "content": {"tracking": "1"}}
    )
    assert _only_error(response)[0] == "extra_forbidden"
    response = client.post(
        f"{BASE}/tasks/{task_id}/variants",
        json={"name": "x", "content": {"task_type": "mobile_plan"}},
    )
    # `mobile_plan` is a registered type now, so its content needs its two offers.
    error_type, loc = _only_error(response)
    assert (error_type, loc[:2], loc[-1]) == ("missing", ["body", "content"], "offers")
    # A task of another type stored in the database: content must match the task's type.
    schema_session.execute(text("UPDATE tasks SET task_type = 'mobile_plan'"))
    schema_session.commit()
    response = client.post(f"{BASE}/tasks/{task_id}/variants", json={"name": "x"})
    assert _only_error(response) == ("task_type_mismatch", ["body", "content", "task_type"])
    assert _count(schema_session, "task_variants") == 0


def test_variant_names_are_unique_per_task_but_not_across_tasks(client):
    experiment_id = create_experiment(client)
    first = create_task(client, experiment_id, "א")
    second = create_task(client, experiment_id, "ב")
    create_variant(client, first, "Same")
    create_variant(client, first, "Other")
    create_variant(client, second, "same")
    response = client.post(f"{BASE}/tasks/{first}/variants", json={"name": " SAME "})
    assert _only_error(response) == ("duplicate_name", ["body", "name"])
    assert len(client.get(f"{BASE}/experiments/{experiment_id}").json()["tasks"]) == 2


def test_variant_edit_keeps_unspecified_fields_and_rejects_null(client):
    task_id = create_task(client, create_experiment(client))
    variant_id = create_variant(client, task_id, instructions="i", scenario="s")
    response = client.patch(f"{BASE}/variants/{variant_id}", json={"scenario": "t"})
    assert (response.json()["instructions"], response.json()["scenario"]) == ("i", "t")
    assert response.json()["version"] == 2
    response = client.patch(f"{BASE}/variants/{variant_id}", json={"scenario": None})
    assert _only_error(response) == ("missing", ["body", "scenario"])


def test_task_edit_keeps_unspecified_fields_and_rejects_null(client):
    task_id = create_task(client, create_experiment(client))
    response = client.patch(f"{BASE}/tasks/{task_id}", json={"description": "d"})
    assert response.status_code == 200, response.text
    name = response.json()["name"]
    for field in ("name", "description"):
        response = client.patch(f"{BASE}/tasks/{task_id}", json={field: None})
        assert _only_error(response) == (
            "blank_name" if field == "name" else "missing",
            ["body", field],
        )
    response = client.patch(f"{BASE}/tasks/{task_id}", json={})
    assert (response.json()["name"], response.json()["description"]) == (name, "d")


def test_openapi_update_schemas_do_not_allow_null():
    schemas = app.openapi()["components"]["schemas"]
    for name in ("TaskUpdate", "VariantUpdate"):
        assert "null" not in str(schemas[name]["properties"]), name


BOUNDARIES = [
    ("experiment", "name", NAME_MAX),
    ("task", "name", NAME_MAX),
    ("task", "description", DESCRIPTION_MAX),
    ("variant", "name", NAME_MAX),
    ("variant", "instructions", INSTRUCTIONS_MAX),
    ("variant", "scenario", SCENARIO_MAX),
    ("variant", "source_materials", SOURCE_MAX),
]


@pytest.mark.parametrize(("entity", "field", "maximum"), BOUNDARIES)
def test_text_of_exactly_the_maximum_is_accepted_and_one_more_is_rejected(
    client, entity, field, maximum
):
    experiment_id = create_experiment(client, "בסיס")
    task_id = create_task(client, experiment_id, "בסיס")

    def post(value: str):
        if entity == "experiment":
            return client.post(f"{BASE}/experiments", json={"name": value})
        if entity == "task":
            return client.post(
                f"{BASE}/experiments/{experiment_id}/tasks",
                json={field: value, "name": "t" if field != "name" else value},
            )
        body = {"name": "v"}
        if field == "source_materials":
            body["content"] = {field: value}
        else:
            body[field] = value
        return client.post(f"{BASE}/tasks/{task_id}/variants", json=body)

    assert post("א" * maximum).status_code == 201
    over = post("ב" * (maximum + 1))
    error_type, loc = _only_error(over)
    assert error_type == "string_too_long"
    assert loc[-1] == field
