"""Minimum V1 composition (Spec 04, task 2.1; Requirements 1.1, 1.2; design C2, I-12)."""

import uuid

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.core.config import Settings
from app.main import create_app

MODULE_PREFIX = "/api/v1/ai-interaction"


@pytest.fixture
def conn(db_connection):
    cfg = Config("alembic.ini")
    cfg.attributes["connection"] = db_connection
    command.upgrade(cfg, "head")
    return db_connection


def _count(conn) -> int:
    return conn.execute(text("SELECT count(*) FROM interaction_record")).scalar_one()


def test_minimum_serves_no_chat_endpoint_and_creates_no_record(conn):
    client = TestClient(create_app(Settings(_env_file=None, release_scope="minimum")))
    assert not [
        p for p in client.get("/api/v1/openapi.json").json()["paths"] if "ai-interaction" in p
    ]

    before = _count(conn)
    url = f"{MODULE_PREFIX}/activities/{uuid.uuid4()}/messages"
    # A credential is sent so that the 404 holds whatever access the participant was assigned.
    headers = {"Authorization": "Bearer synthetic-credential"}
    body = {"request_key": str(uuid.uuid4()), "content": "synthetic message"}
    assert client.post(url, json=body, headers=headers).status_code == 404
    assert client.get(url, headers=headers).status_code == 404
    assert _count(conn) == before
