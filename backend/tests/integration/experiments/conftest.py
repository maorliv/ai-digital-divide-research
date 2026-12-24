import uuid
from collections.abc import Iterator
from datetime import UTC, datetime

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session, sessionmaker

from app.core.clock import FixedClock, get_clock
from app.core.database import get_session
from app.main import app

BASE = "/api/v1/researcher"


@pytest.fixture
def schema_session(db_connection, db_session) -> Session:
    """A session on the real migrated schema, inside the per-test rolled-back transaction."""
    cfg = Config("alembic.ini")
    cfg.attributes["connection"] = db_connection
    command.upgrade(cfg, "head")
    return db_session


@pytest.fixture
def client(schema_session: Session, clock: FixedClock) -> Iterator[TestClient]:
    app.dependency_overrides[get_session] = lambda: schema_session
    app.dependency_overrides[get_clock] = lambda: clock
    yield TestClient(app, raise_server_exceptions=False)
    app.dependency_overrides.clear()


@pytest.fixture
def committed_engine(test_database_url: str) -> Iterator:
    """A throwaway committed database, for tests that need real concurrent transactions."""
    url = make_url(test_database_url)
    name = f"{url.database}_{uuid.uuid4().hex[:8]}"
    admin = create_engine(url.set(database="postgres"), isolation_level="AUTOCOMMIT")
    with admin.connect() as conn:
        conn.execute(text(f'CREATE DATABASE "{name}"'))
    engine = create_engine(url.set(database=name))
    try:
        cfg = Config("alembic.ini")
        with engine.begin() as conn:
            cfg.attributes["connection"] = conn
            command.upgrade(cfg, "head")
        yield engine
    finally:
        engine.dispose()
        with admin.connect() as conn:
            conn.execute(text(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)'))
        admin.dispose()


@pytest.fixture
def committed_client_factory(committed_engine, clock: FixedClock):
    """Each request gets its own session on the committed database."""
    factory = sessionmaker(bind=committed_engine, expire_on_commit=False)

    def _session() -> Iterator[Session]:
        with factory() as session:
            yield session

    app.dependency_overrides[get_session] = _session
    app.dependency_overrides[get_clock] = lambda: clock
    yield lambda: TestClient(app, raise_server_exceptions=False)
    app.dependency_overrides.clear()


def create_experiment(client: TestClient, name: str = "ניסוי א") -> str:
    response = client.post(f"{BASE}/experiments", json={"name": name})
    assert response.status_code == 201, response.text
    return response.json()["id"]


def create_task(client: TestClient, experiment_id: str, name: str = "משימה", **extra) -> str:
    response = client.post(
        f"{BASE}/experiments/{experiment_id}/tasks", json={"name": name, **extra}
    )
    assert response.status_code == 201, response.text
    return response.json()["id"]


def create_variant(client: TestClient, task_id: str, name: str = "גרסה", **extra) -> str:
    response = client.post(f"{BASE}/tasks/{task_id}/variants", json={"name": name, **extra})
    assert response.status_code == 201, response.text
    return response.json()["id"]


def freeze(session: Session, experiment_id: str) -> None:
    """Freeze directly in the database, as the assignment commit of a later batch will."""
    session.execute(
        text("UPDATE experiments SET frozen_at = :t, definition_ref = :r WHERE id = :i"),
        {"t": datetime(2026, 1, 2, tzinfo=UTC), "r": str(uuid.uuid4()), "i": experiment_id},
    )
    session.commit()
