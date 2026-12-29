# ruff: noqa: F811  (imported pytest fixtures are re-declared as test arguments)
"""The overview load through HTTP over the real Participants, Experiments and Runtime services
on a committed PostgreSQL database (Spec 05 task 4.1: IT-8, IT-9, UT-9)."""

import json
import time
import uuid
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import sessionmaker

from app.core.clock import get_clock
from app.main import app
from app.modules.experiments import service as real_experiments
from app.modules.monitoring import router as monitoring_router
from app.modules.monitoring.gateways import ProviderOp, Providers
from app.modules.monitoring.providers import real_providers
from app.modules.participants import service as real_participants
from app.modules.runtime.service import RuntimeService
from tests.integration.runtime.test_contract_real_providers import (  # noqa: F401  (fixtures)
    Definition,
    _assigned,
    committed_engine,
    db,
    definition,
    new_session,
    real_lock,
)

RAW_OUTPUT = "RAW-ANSWER-<b>markup</b> שלום hello"


def _url(experiment_id) -> str:
    return f"/api/v1/researcher/experiments/{experiment_id}/monitoring/overview"


@pytest.fixture
def counted():
    """Real providers wrapped to count the calls of each source."""
    calls: dict[str, int] = {}
    real = real_providers()

    def wrap(op: ProviderOp) -> ProviderOp:
        def counting(*args, **kwargs):
            calls[op.source] = calls.get(op.source, 0) + 1
            return op.call(*args, **kwargs)

        return ProviderOp(op.source, counting, op.not_found, op.technical)

    wrapped = Providers(**{name: wrap(op) for name, op in real.__dict__.items()})
    return wrapped, calls


@pytest.fixture
def client(committed_engine, clock, counted):
    factory = sessionmaker(bind=committed_engine, expire_on_commit=False)
    app.dependency_overrides[monitoring_router.get_snapshot_session_factory] = lambda: factory
    app.dependency_overrides[monitoring_router.get_providers] = lambda: counted[0]
    app.dependency_overrides[get_clock] = lambda: clock
    yield TestClient(app, raise_server_exceptions=False)
    app.dependency_overrides.clear()


def test_several_participants_each_get_their_own_state_from_the_real_services(
    client, new_session, db, definition, clock
):
    done, working, idle = (_assigned(db, definition) for _ in range(3))
    unassigned = db.participant(definition.experiment_id)
    clock.set(datetime.now(UTC) + timedelta(hours=1))
    service = RuntimeService(new_session(), clock, real_participants, real_experiments)
    path = real_experiments.get_execution_path(
        new_session(), definition.path_ids[0], definition.ref
    )
    first = service.start_current(done, None)
    service.submit(done, first.activity_id, uuid.uuid4(), RAW_OUTPUT, clock.now())
    second = service.start_current(done, path.activities[1].activity_id)
    service.submit(done, second.activity_id, uuid.uuid4(), RAW_OUTPUT, clock.now())
    service.start_current(working, None)

    response = client.get(_url(definition.experiment_id))

    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    body = response.json()
    rows = {r["participant_id"]: r for r in body["rows"]}
    state = {pid: rows[str(pid)]["state"]["value"] for pid in (done, working, idle, unassigned)}
    # Other participants' submissions do not make anyone look inconsistent.
    assert state == {
        done: "completed",
        working: "in_progress",
        idle: "not_started",
        unassigned: "unassigned",
    }
    assert rows[str(done)]["count"] == {
        "kind": "fraction", "confirmed": 2, "planned": 2, "submitted": None,
    }  # fmt: skip
    assert rows[str(unassigned)]["count"]["kind"] == "dash"
    assert rows[str(done)]["path_name"]["status"] == "available"
    assert body["coverage"]["complete"] is True and body["coverage"]["integrity_warning"] is False
    assert sum(body["summary"]["counts"].values()) == len(body["rows"])
    # UT-9: no raw output, partial output or message in the response.
    assert RAW_OUTPUT not in response.text
    assert "raw_output" not in response.text and "partial_output" not in response.text


def test_provider_call_counts_with_sixty_synthetic_participants(
    client, counted, db, definition, record_property
):
    for index in range(60):
        _assigned(db, definition, path_index=index % 2)
    _, calls = counted

    started = time.perf_counter()
    response = client.get(_url(definition.experiment_id))
    elapsed_ms = (time.perf_counter() - started) * 1000

    body = response.json()
    assigned = sum(1 for r in body["rows"] if r["path_id"] is not None)
    assert assigned >= 60
    # 1 roster, 1 labels, 1 plan per distinct (path, reference), 1 submissions, 1 progress each.
    assert calls == {
        "roster": 1, "labels": 1, "plan": 2, "submissions": 1, "progress": assigned,
    }  # fmt: skip
    # Recorded, never asserted (IT-9).
    record_property("overview_participants", len(body["rows"]))
    record_property("overview_response_bytes", len(response.content))
    record_property("overview_latency_ms", round(elapsed_ms, 1))


def test_a_known_empty_experiment_and_an_unknown_one_are_told_apart(client, db):
    empty = db.experiment(paths=0).experiment_id
    with db.engine.begin() as conn:  # a valid definition has its two conditions
        for key in ("ai", "no_ai"):
            conn.execute(
                text(
                    "INSERT INTO conditions (id, experiment_id, key, display_name,"
                    " ai_access_allowed, created_at, updated_at)"
                    " VALUES (:i, :e, :k, :k, :a, now(), now())"
                ),
                {"i": uuid.uuid4(), "e": empty, "k": key, "a": key == "ai"},
            )
    response = client.get(_url(empty))
    assert response.status_code == 200
    body = response.json()
    assert body["rows"] == [] and set(body["summary"]["counts"].values()) == {0}

    unknown = client.get(_url(uuid.uuid4()))
    assert unknown.status_code == 404
    assert unknown.json() == {"detail": {"code": "experiment_not_found"}}
    assert unknown.headers["cache-control"] == "no-store"


def test_a_failed_progress_read_for_one_participant_leaves_the_others_untouched(
    client, definition, db
):
    broken, fine = _assigned(db, definition), _assigned(db, definition)
    real = real_providers()

    def failing(session, participant_id):
        if participant_id == broken:
            raise OperationalError("SELECT secret-code-123", {}, Exception("secret-code-123"))
        return real.get_progress.call(session, participant_id)

    providers = Providers(**{**real.__dict__, "get_progress": ProviderOp("progress", failing)})
    app.dependency_overrides[monitoring_router.get_providers] = lambda: providers

    body = client.get(_url(definition.experiment_id)).json()
    rows = {r["participant_id"]: r for r in body["rows"]}
    assert rows[str(broken)]["state"]["value"] == "unknown"
    assert rows[str(broken)]["state"]["reason"] == "progress_read_failed"
    assert rows[str(fine)]["state"]["value"] == "not_started"
    assert body["summary"]["counts"]["unknown"] >= 1
    assert body["coverage"]["complete"] is False
    assert body["coverage"]["affected_sources"] == ["progress"]
    assert "secret-code-123" not in json.dumps(body)
