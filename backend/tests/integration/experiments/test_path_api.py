import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from app.main import app
from app.modules.experiments import queries
from tests.integration.experiments.conftest import (
    BASE,
    create_experiment,
    create_task,
    create_variant,
    freeze,
)


def _path(client, experiment_id: str, name: str = "מסלול") -> str:
    response = client.post(f"{BASE}/experiments/{experiment_id}/paths", json={"name": name})
    assert response.status_code == 201, response.text
    return response.json()["id"]


def _conditions(client, experiment_id: str) -> dict[str, str]:
    detail = client.get(f"{BASE}/experiments/{experiment_id}").json()
    return {c["key"]: c["id"] for c in detail["conditions"]}


def _save(client, path_id: str, activities: list[dict], name: str = "מסלול"):
    return client.put(f"{BASE}/paths/{path_id}", json={"name": name, "activities": activities})


def _full(variant_id: str, condition_id: str, **extra) -> dict:
    return {"task_variant_id": variant_id, "condition_id": condition_id, **extra}


@pytest.fixture
def world(client):
    experiment = create_experiment(client)
    task = create_task(client, experiment)
    return {
        "experiment": experiment,
        "task": task,
        "variant": create_variant(client, task, "א", instructions="הוראות"),
        "other_variant": create_variant(client, task, "ב", instructions="הוראות"),
        "conditions": _conditions(client, experiment),
    }


def _stored(session, path_id: str) -> list[tuple]:
    session.expire_all()
    return [
        tuple(row)
        for row in session.execute(
            text(
                "SELECT id, position, task_variant_id, condition_id FROM activities "
                "WHERE path_id = :p ORDER BY position"
            ),
            {"p": path_id},
        ).all()
    ]


def _error_type(response) -> str:
    assert response.status_code == 422, response.text
    (error,) = response.json()["detail"]
    return error["type"]


def test_a_new_path_is_empty_and_not_assignable(client, world):
    response = client.post(
        f"{BASE}/experiments/{world['experiment']}/paths", json={"name": "  מסלול א  "}
    )
    assert response.status_code == 201
    body = response.json()
    assert body["name"] == "מסלול א"
    assert body["activities"] == []
    assert body["assignable"] is False
    assert body["issues"] == [
        {"code": "PATH_HAS_NO_ACTIVITIES", "activity_id": None, "position": None}
    ]


def test_duplicate_and_case_variant_names_are_rejected(client, world):
    _path(client, world["experiment"], "Path A")
    for name in ("Path A", "  path a ", "PATH A"):
        response = client.post(
            f"{BASE}/experiments/{world['experiment']}/paths", json={"name": name}
        )
        assert _error_type(response) == "duplicate_name"
    other = create_experiment(client, "אחר")
    assert (
        client.post(f"{BASE}/experiments/{other}/paths", json={"name": "Path A"}).status_code == 201
    )


@pytest.mark.parametrize("name", ["", "   "])
def test_a_blank_path_name_is_rejected(client, world, name):
    response = client.post(f"{BASE}/experiments/{world['experiment']}/paths", json={"name": name})
    assert _error_type(response) == "blank_name"


def test_renaming_to_another_paths_name_is_rejected_and_keeps_the_name(client, world):
    _path(client, world["experiment"], "One")
    second = _path(client, world["experiment"], "Two")
    assert _error_type(_save(client, second, [], name=" one ")) == "duplicate_name"
    assert _save(client, second, [], name="Three").json()["name"] == "Three"


def test_path_routes_reject_a_frozen_experiment(client, schema_session, world):
    path_id = _path(client, world["experiment"])
    freeze(schema_session, world["experiment"])
    created = client.post(f"{BASE}/experiments/{world['experiment']}/paths", json={"name": "x"})
    saved = _save(client, path_id, [])
    for response in (created, saved):
        assert (response.status_code, response.json()) == (
            409,
            {"detail": {"code": "EXPERIMENT_FROZEN"}},
        )


def test_unknown_path_is_not_found(client):
    response = _save(client, "00000000-0000-4000-8000-000000000000", [])
    assert (response.status_code, response.json()) == (404, {"detail": {"code": "PATH_NOT_FOUND"}})


def test_add_remove_and_reorder_keep_ids_and_positions_consecutive(client, schema_session, world):
    v, c = world["variant"], world["conditions"]["ai"]
    path_id = _path(client, world["experiment"])
    first = _save(client, path_id, [_full(v, c), _full(v, c), _full(v, c)]).json()
    ids = [a["activity_id"] for a in first["activities"]]
    assert [a["position"] for a in first["activities"]] == [1, 2, 3]
    assert len(set(ids)) == 3

    reordered = _save(
        client,
        path_id,
        [_full(v, c, activity_id=ids[2]), _full(v, c, activity_id=ids[0]), _full(v, c)],
    ).json()
    new_ids = [a["activity_id"] for a in reordered["activities"]]
    assert new_ids[:2] == [ids[2], ids[0]]
    assert ids[1] not in new_ids
    assert new_ids[2] not in ids
    assert [a["position"] for a in reordered["activities"]] == [1, 2, 3]
    assert [row[0] for row in _stored(schema_session, path_id)] == [
        __import__("uuid").UUID(i) for i in new_ids
    ]


def test_no_activity_id_is_shared_between_paths(client, schema_session, world):
    v, c = world["variant"], world["conditions"]["ai"]
    first, second = _path(client, world["experiment"], "1"), _path(client, world["experiment"], "2")
    _save(client, first, [_full(v, c), _full(v, c)], name="1")
    _save(client, second, [_full(v, c), _full(v, c)], name="2")
    rows = schema_session.execute(text("SELECT id FROM activities")).scalars().all()
    assert len(rows) == len(set(rows)) == 4
    foreign = _stored(schema_session, first)[0][0]
    response = _save(client, second, [_full(v, c, activity_id=str(foreign))], name="2")
    assert _error_type(response) == "unknown_activity_id"


@pytest.mark.parametrize("kind", ["unknown", "duplicate"])
def test_unknown_or_duplicated_activity_ids_persist_nothing(client, schema_session, world, kind):
    v, c = world["variant"], world["conditions"]["ai"]
    path_id = _path(client, world["experiment"])
    saved = _save(client, path_id, [_full(v, c), _full(v, c)]).json()
    before = _stored(schema_session, path_id)
    known = saved["activities"][0]["activity_id"]
    items = (
        [_full(v, c, activity_id="00000000-0000-4000-8000-000000000001")]
        if kind == "unknown"
        else [_full(v, c, activity_id=known), _full(v, c, activity_id=known)]
    )
    response = _save(client, path_id, items, name="renamed")
    assert _error_type(response) in {"unknown_activity_id", "duplicate_activity_id"}
    assert _stored(schema_session, path_id) == before
    name = schema_session.execute(text("SELECT name FROM execution_paths")).scalar_one()
    assert name == "מסלול"


def test_a_variant_may_repeat_in_a_path_and_in_other_paths_with_any_condition(client, world):
    v, conds = world["variant"], world["conditions"]
    items = [_full(v, conds["ai"]), _full(v, conds["no_ai"]), _full(v, conds["ai"])]
    for name in ("1", "2"):
        path_id = _path(client, world["experiment"], name)
        body = _save(client, path_id, items, name=name).json()
        assert body["assignable"] is True
        assert body["issues"] == []


def test_removing_the_last_activity_leaves_a_saved_non_assignable_path(
    client, schema_session, world
):
    v, c = world["variant"], world["conditions"]["ai"]
    path_id = _path(client, world["experiment"])
    assert _save(client, path_id, [_full(v, c)]).json()["assignable"] is True
    body = _save(client, path_id, []).json()
    assert body["assignable"] is False
    assert [i["code"] for i in body["issues"]] == ["PATH_HAS_NO_ACTIVITIES"]
    assert _stored(schema_session, path_id) == []


def test_an_edit_that_makes_an_assignable_path_not_assignable_is_accepted(client, world):
    v, c = world["variant"], world["conditions"]["ai"]
    path_id = _path(client, world["experiment"])
    assert _save(client, path_id, [_full(v, c)]).json()["assignable"] is True
    activity_id = client.put(
        f"{BASE}/paths/{path_id}", json={"name": "מסלול", "activities": [_full(v, c)]}
    ).json()["activities"][0]["activity_id"]
    response = _save(
        client, path_id, [{"activity_id": activity_id, "task_variant_id": v, "condition_id": None}]
    )
    assert response.status_code == 200
    assert response.json()["issues"] == [
        {"code": "ACTIVITY_CONDITION_NOT_SELECTED", "activity_id": activity_id, "position": 1}
    ]


def test_drafts_with_missing_selections_save_with_their_report(client, world):
    path_id = _path(client, world["experiment"])
    body = _save(client, path_id, [{}, {}]).json()
    assert [(i["code"], i["position"]) for i in body["issues"]] == [
        ("ACTIVITY_VARIANT_NOT_SELECTED", 1),
        ("ACTIVITY_CONDITION_NOT_SELECTED", 1),
        ("ACTIVITY_VARIANT_NOT_SELECTED", 2),
        ("ACTIVITY_CONDITION_NOT_SELECTED", 2),
    ]


def test_a_cross_experiment_reference_is_rejected_by_the_service_and_by_the_database(
    client, schema_session, world
):
    other = create_experiment(client, "אחר")
    other_variant = create_variant(client, create_task(client, other), "זר", instructions="x")
    other_condition = _conditions(client, other)["ai"]
    path_id = _path(client, world["experiment"])
    v, c = world["variant"], world["conditions"]["ai"]
    before = _stored(schema_session, path_id)

    bad_variant = _save(client, path_id, [_full(other_variant, c)])
    assert _error_type(bad_variant) == "unknown_task_variant"
    bad_condition = _save(client, path_id, [_full(v, other_condition)])
    assert _error_type(bad_condition) == "unknown_condition"
    assert _stored(schema_session, path_id) == before

    with pytest.raises(IntegrityError):
        with schema_session.begin_nested():
            schema_session.execute(
                text(
                    "INSERT INTO activities (id, path_id, experiment_id, position, "
                    "task_variant_id, condition_id, created_at, updated_at) "
                    "SELECT gen_random_uuid(), :p, :e, 1, :v, NULL, now(), now()"
                ),
                {"p": path_id, "e": world["experiment"], "v": other_variant},
            )


def test_incomplete_variant_lists_every_affected_activity_of_every_using_path(client, world):
    task = world["task"]
    blank = create_variant(client, task, "ריק")  # blank instructions
    conds = world["conditions"]
    good, ai = world["variant"], conds["ai"]
    first, second = _path(client, world["experiment"], "1"), _path(client, world["experiment"], "2")
    one = _save(
        client, first, [_full(blank, ai), _full(good, ai), _full(blank, conds["no_ai"])], "1"
    )
    two = _save(client, second, [_full(good, ai), _full(blank, ai)], "2")
    pairs = lambda r: [(i["code"], i["position"]) for i in r.json()["issues"]]  # noqa: E731
    assert pairs(one) == [("VARIANT_CONTENT_INCOMPLETE", 1), ("VARIANT_CONTENT_INCOMPLETE", 3)]
    assert pairs(two) == [("VARIANT_CONTENT_INCOMPLETE", 2)]
    assert one.json()["assignable"] is False


def test_all_issues_of_a_multi_issue_path_are_listed_in_order(client, world):
    blank = create_variant(client, world["task"], "ריק")
    c = world["conditions"]["ai"]
    path_id = _path(client, world["experiment"])
    body = _save(
        client, path_id, [{"condition_id": c}, _full(blank, c), {"task_variant_id": blank}]
    ).json()
    assert [(i["code"], i["position"]) for i in body["issues"]] == [
        ("ACTIVITY_VARIANT_NOT_SELECTED", 1),
        ("VARIANT_CONTENT_INCOMPLETE", 2),
        ("ACTIVITY_CONDITION_NOT_SELECTED", 3),
        ("VARIANT_CONTENT_INCOMPLETE", 3),
    ]
    assert all(i["activity_id"] for i in body["issues"])


def test_a_failure_part_way_through_the_save_keeps_the_previous_order(
    committed_engine, committed_client_factory, monkeypatch
):
    client = committed_client_factory()
    experiment = create_experiment(client)
    variant = create_variant(client, create_task(client, experiment), instructions="x")
    c = _conditions(client, experiment)["ai"]
    path_id = _path(client, experiment)
    saved = _save(client, path_id, [_full(variant, c), _full(variant, c)]).json()
    ids = [a["activity_id"] for a in saved["activities"]]

    def read() -> tuple:
        with committed_engine.connect() as conn:
            rows = conn.execute(
                text("SELECT id::text, position FROM activities ORDER BY position")
            ).all()
            revision = conn.execute(text("SELECT revision FROM experiments")).scalar_one()
            return tuple(map(tuple, rows)), revision

    before = read()

    def boom(*args, **kwargs):
        raise RuntimeError("forced failure after the changes were flushed")

    monkeypatch.setattr(queries, "evaluate_path", boom)
    response = _save(
        client, path_id, [_full(variant, c, activity_id=ids[1]), _full(variant, c)], name="חדש"
    )
    assert response.status_code == 500
    monkeypatch.undo()
    assert read() == before
    with committed_engine.connect() as conn:
        assert conn.execute(text("SELECT name FROM execution_paths")).scalar_one() == "מסלול"


def test_there_is_no_path_generation_or_randomization_route():
    paths = set(app.openapi()["paths"])
    path_routes = {p for p in paths if "path" in p}
    assert path_routes == {
        f"{BASE}/experiments/{{experiment_id}}/paths",
        f"{BASE}/paths/{{path_id}}",
    }
