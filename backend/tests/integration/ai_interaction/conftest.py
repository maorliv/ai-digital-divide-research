"""Fixtures of the chat integration tests. Providers are contract-conforming fakes."""

from collections.abc import Iterator

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import text
from sqlalchemy.engine import Connection
from sqlalchemy.orm import Session

CREDENTIAL = "synthetic-credential"
HEADERS = {"Authorization": f"Bearer {CREDENTIAL}"}
URL = "/api/v1/ai-interaction/activities/{}/messages"


@pytest.fixture
def migrated_connection(db_connection: Connection) -> Connection:
    cfg = Config("alembic.ini")
    cfg.attributes["connection"] = db_connection
    command.upgrade(cfg, "head")
    return db_connection


@pytest.fixture
def chat_session(migrated_connection: Connection) -> Iterator[Session]:
    # Session commits only release savepoints, so nothing outlives the test.
    with Session(bind=migrated_connection, join_transaction_mode="create_savepoint") as session:
        yield session


def stored_rows(connection: Connection) -> list[dict]:
    return [
        dict(row._mapping)
        for row in connection.execute(
            text(
                "SELECT interaction_id, participant_id, activity_id, sequence, sender, content,"
                " created_at, request_key FROM interaction_record"
                " ORDER BY participant_id, activity_id, sequence"
            )
        )
    ]
