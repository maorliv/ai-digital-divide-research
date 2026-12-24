import inspect
import logging
import threading
from datetime import timedelta

from fastapi.routing import APIRoute
from sqlalchemy import text
from sqlalchemy.exc import OperationalError

from app.core.routing import researcher_router
from app.modules.experiments import authoring
from tests.integration.experiments.conftest import (
    BASE,
    create_experiment,
    create_task,
    create_variant,
    freeze,
)

MUTATING_METHODS = {"POST", "PUT", "PATCH", "DELETE"}
# Creation of a new experiment edits no existing definition, so it has no gateway.
GATEWAY_EXEMPT_ROUTES = {("POST", f"{BASE}/experiments")}
GATEWAY_EXEMPT_FUNCTIONS = {"create_experiment", "editable_experiment", "name_key"}


def _mutating_routes() -> set[tuple[str, str]]:
    return {
        (method, route.path)
        for route in researcher_router.routes
        if isinstance(route, APIRoute)
        # Participants routes write assignments, not the definition this gateway protects.
        and route.endpoint.__module__.startswith("app.modules.experiments")
        for method in route.methods
        if method in MUTATING_METHODS
    }


def _requests(ids: dict[str, str]) -> dict[tuple[str, str], dict]:
    """One valid request per mutating route. A new route fails the coverage test until added."""
    return {
        ("PATCH", f"{BASE}/experiments/{{experiment_id}}"): {
            "url": f"{BASE}/experiments/{ids['experiment']}",
            "json": {"name": "שם אחר"},
        },
        ("POST", f"{BASE}/experiments/{{experiment_id}}/tasks"): {
            "url": f"{BASE}/experiments/{ids['experiment']}/tasks",
            "json": {"name": "משימה חדשה"},
        },
        ("PATCH", f"{BASE}/tasks/{{task_id}}"): {
            "url": f"{BASE}/tasks/{ids['task']}",
            "json": {"description": "חדש"},
        },
        ("POST", f"{BASE}/tasks/{{task_id}}/variants"): {
            "url": f"{BASE}/tasks/{ids['task']}/variants",
            "json": {"name": "גרסה חדשה", "instructions": "x"},
        },
        ("PATCH", f"{BASE}/variants/{{variant_id}}"): {
            "url": f"{BASE}/variants/{ids['variant']}",
            "json": {"instructions": "חדש"},
        },
        ("POST", f"{BASE}/experiments/{{experiment_id}}/paths"): {
            "url": f"{BASE}/experiments/{ids['experiment']}/paths",
            "json": {"name": "new path"},
        },
        ("PUT", f"{BASE}/paths/{{path_id}}"): {
            "url": f"{BASE}/paths/{ids['path']}",
            "json": {"name": "renamed", "activities": [{}]},
        },
    }


def _seed(client) -> dict[str, str]:
    experiment = create_experiment(client)
    task = create_task(client, experiment)
    return {
        "experiment": experiment,
        "task": task,
        "variant": create_variant(client, task),
        "path": client.post(f"{BASE}/experiments/{experiment}/paths", json={"name": "p"}).json()[
            "id"
        ],
    }


def _snapshot(session) -> dict[str, list]:
    session.expire_all()
    return {
        table: [
            tuple(row) for row in session.execute(text(f"SELECT * FROM {table} ORDER BY id")).all()
        ]
        for table in (
            "experiments",
            "conditions",
            "tasks",
            "task_variants",
            "execution_paths",
            "activities",
        )
    }


def test_every_mutating_route_is_covered_by_the_gateway_test_table():
    # Compare by route template, independent of any concrete id.
    templates = {
        key for key in _requests(dict.fromkeys(("experiment", "task", "variant", "path"), "x"))
    }
    assert _mutating_routes() == templates | GATEWAY_EXEMPT_ROUTES


def test_every_authoring_edit_function_uses_the_gateway():
    functions = [
        fn
        for name, fn in inspect.getmembers(authoring, inspect.isfunction)
        if fn.__module__ == authoring.__name__
        and not name.startswith("_")
        and name not in GATEWAY_EXEMPT_FUNCTIONS
    ]
    assert functions
    for fn in functions:
        assert "editable_experiment(" in inspect.getsource(fn), fn.__name__


def test_frozen_experiment_rejects_every_edit_route_and_changes_nothing(
    client, schema_session, monkeypatch
):
    ids = _seed(client)
    freeze(schema_session, ids["experiment"])
    entered: list[object] = []
    real = authoring.editable_experiment

    def spy(db, experiment_id, clock):
        entered.append(experiment_id)
        return real(db, experiment_id, clock)

    monkeypatch.setattr(authoring, "editable_experiment", spy)
    before = _snapshot(schema_session)
    requests = _requests(ids)
    assert requests
    for (method, template), request in requests.items():
        entered.clear()
        response = client.request(method, request["url"], json=request["json"])
        assert (response.status_code, response.json()) == (
            409,
            {"detail": {"code": "EXPERIMENT_FROZEN"}},
        ), template
        assert len(entered) == 1, template
        assert _snapshot(schema_session) == before, template


def test_frozen_check_comes_before_service_level_validation(client, schema_session):
    ids = _seed(client)
    freeze(schema_session, ids["experiment"])
    # A name that duplicates the existing task would be a 422 on a draft.
    response = client.post(f"{BASE}/experiments/{ids['experiment']}/tasks", json={"name": "משימה"})
    assert response.status_code == 409


def test_other_experiments_stay_editable_while_one_is_frozen(client, schema_session):
    frozen = _seed(client)
    other = _seed(client)
    freeze(schema_session, frozen["experiment"])
    assert client.patch(f"{BASE}/tasks/{other['task']}", json={"name": "חדש"}).status_code == 200
    assert (
        client.post(f"{BASE}/tasks/{other['task']}/variants", json={"name": "עוד"}).status_code
        == 201
    )


def test_an_edit_never_changes_definition_ref_or_frozen_at(client, schema_session):
    ids = _seed(client)
    client.patch(f"{BASE}/experiments/{ids['experiment']}", json={"name": "חדש"})
    client.patch(f"{BASE}/variants/{ids['variant']}", json={"scenario": "s"})
    assert schema_session.execute(
        text("SELECT frozen_at, definition_ref FROM experiments")
    ).one() == (None, None)


def test_each_edit_increases_revision_once(client, schema_session, clock):
    ids = _seed(client)  # experiment + task + variant + path creation: revision 1 -> 4
    clock.set(clock.now() + timedelta(minutes=5))
    client.patch(f"{BASE}/tasks/{ids['task']}", json={"description": "d"})
    revision, updated_at = schema_session.execute(
        text("SELECT revision, updated_at FROM experiments")
    ).one()
    assert (revision, updated_at) == (5, clock.now())


def test_a_failed_commit_answers_with_an_error_and_stores_nothing(
    client, schema_session, monkeypatch
):
    experiment_id = create_experiment(client)
    before = _snapshot(schema_session)

    def failing_commit():
        raise OperationalError("COMMIT", {}, Exception("connection lost"))

    monkeypatch.setattr(schema_session, "commit", failing_commit)
    response = client.post(f"{BASE}/experiments/{experiment_id}/tasks", json={"name": "x"})
    assert response.status_code == 500
    assert response.json() == {"detail": "Internal server error"}
    monkeypatch.undo()
    assert _snapshot(schema_session) == before


def test_error_paths_never_log_researcher_entered_text(client, schema_session, caplog):
    marker = "סוד-MARKER-7f3a"
    caplog.set_level(logging.DEBUG)
    ids = _seed(client)
    create_task(client, ids["experiment"], marker)
    base_tasks = f"{BASE}/experiments/{ids['experiment']}/tasks"
    client.post(base_tasks, json={"name": marker.upper()})  # duplicate
    client.post(base_tasks, json={"name": " ", "description": marker})  # blank
    client.post(base_tasks, json={"name": "t", "description": marker * 500})  # too long
    client.post(base_tasks, json={"name": "t", marker: marker})  # unknown key
    client.post(f"{BASE}/tasks/{ids['task']}/variants", json={"name": "v", "scenario": None})
    client.post(
        f"{BASE}/tasks/{ids['task']}/variants",
        json={"name": "v", "content": {"source_materials": 5, marker: marker}},
    )
    freeze(schema_session, ids["experiment"])
    client.post(base_tasks, json={"name": marker + "2"})
    client.patch(f"{BASE}/variants/{ids['variant']}", json={"instructions": marker})
    assert caplog.records
    assert marker not in caplog.text
    assert marker.upper() not in caplog.text


def test_a_lock_timeout_is_the_retryable_busy_error(
    committed_engine, committed_client_factory, monkeypatch
):
    client = committed_client_factory()
    experiment_id = create_experiment(client)
    monkeypatch.setattr(authoring, "LOCK_TIMEOUT", "200ms")
    with committed_engine.connect() as holder:
        holder.execute(text("SELECT id FROM experiments FOR UPDATE"))
        response = client.post(f"{BASE}/experiments/{experiment_id}/tasks", json={"name": "x"})
        holder.rollback()
    assert (response.status_code, response.json()) == (
        409,
        {"detail": {"code": "EXPERIMENT_BUSY"}},
    )
    assert (
        client.post(f"{BASE}/experiments/{experiment_id}/tasks", json={"name": "x"}).status_code
        == 201
    )


def _race(make_client, requests: list[dict]) -> list[int]:
    barrier = threading.Barrier(len(requests))
    statuses: list[int] = [0] * len(requests)

    def run(index: int) -> None:
        client = make_client()
        barrier.wait()
        statuses[index] = client.request(**requests[index]).status_code

    threads = [threading.Thread(target=run, args=(i,)) for i in range(len(requests))]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    return statuses


def test_concurrent_creation_of_the_same_task_name_ends_with_one_task(
    committed_engine, committed_client_factory
):
    experiment_id = create_experiment(committed_client_factory())
    request = {
        "method": "POST",
        "url": f"{BASE}/experiments/{experiment_id}/tasks",
        "json": {"name": "Race"},
    }
    statuses = _race(committed_client_factory, [request, {**request, "json": {"name": " race"}}])
    assert sorted(statuses) == [201, 422]
    with committed_engine.connect() as conn:
        assert conn.execute(text("SELECT count(*) FROM tasks")).scalar_one() == 1
        assert conn.execute(text("SELECT revision FROM experiments")).scalar_one() == 2


def test_concurrent_creation_of_the_same_variant_name_ends_with_one_variant(
    committed_engine, committed_client_factory
):
    client = committed_client_factory()
    task_id = create_task(client, create_experiment(client))
    request = {
        "method": "POST",
        "url": f"{BASE}/tasks/{task_id}/variants",
        "json": {"name": "Race"},
    }
    statuses = _race(committed_client_factory, [request, {**request, "json": {"name": "RACE"}}])
    assert sorted(statuses) == [201, 422]
    with committed_engine.connect() as conn:
        assert conn.execute(text("SELECT count(*) FROM task_variants")).scalar_one() == 1
