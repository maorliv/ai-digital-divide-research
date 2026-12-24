import uuid
from datetime import UTC, datetime

import pytest
from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import inspect, text
from sqlalchemy.exc import IntegrityError

NOW = datetime(2026, 1, 1, 12, 0, tzinfo=UTC)
PARTICIPANT = str(uuid.uuid4())
ACTIVITY = str(uuid.uuid4())


@pytest.fixture
def conn(db_connection):
    cfg = Config("alembic.ini")
    cfg.attributes["connection"] = db_connection
    command.upgrade(cfg, "head")
    return db_connection


def _insert(conn, **overrides):
    values = {
        "interaction_id": str(uuid.uuid4()),
        "participant_id": PARTICIPANT,
        "activity_id": ACTIVITY,
        "sequence": 1,
        "sender": "participant",
        "content": "hello",
        "created_at": NOW,
        "request_key": str(uuid.uuid4()),
    }
    values.update(overrides)
    cols = ", ".join(values)
    params = ", ".join(f":{k}" for k in values)
    conn.execute(text(f"INSERT INTO interaction_record ({cols}) VALUES ({params})"), values)
    return values


def _rejected(conn, **overrides):
    with pytest.raises(IntegrityError):
        with conn.begin_nested():
            _insert(conn, **overrides)


def test_single_head_and_table_created(conn):
    cfg = Config("alembic.ini")
    assert len(ScriptDirectory.from_config(cfg).get_heads()) == 1
    assert "interaction_record" in inspect(conn).get_table_names()


def test_valid_turn_is_accepted(conn):
    key = str(uuid.uuid4())
    _insert(conn, sequence=1, sender="participant", request_key=key)
    _insert(conn, sequence=2, sender="assistant", request_key=key)


def test_duplicate_sequence_rejected(conn):
    _insert(conn, sequence=1)
    _rejected(conn, sequence=1)


def test_duplicate_request_key_and_sender_rejected(conn):
    key = str(uuid.uuid4())
    _insert(conn, sequence=1, request_key=key)
    _rejected(conn, sequence=3, request_key=key)


def test_wrong_sender_rejected(conn):
    _rejected(conn, sender="system")


def test_parity_violation_rejected(conn):
    _rejected(conn, sender="participant", sequence=2)
    _rejected(conn, sender="assistant", sequence=1)


def test_non_positive_sequence_rejected(conn):
    _rejected(conn, sender="assistant", sequence=0)


def test_empty_content_rejected(conn):
    _rejected(conn, content="")


def test_content_round_trips_unchanged(conn):
    content = "  שלום עולם\nשורה שנייה\r\n  "
    row = _insert(conn, content=content)
    stored = conn.execute(
        text("SELECT content FROM interaction_record WHERE interaction_id = :i"),
        {"i": row["interaction_id"]},
    ).scalar()
    assert stored == content


def test_no_forbidden_columns(conn):
    columns = {c["name"] for c in inspect(conn).get_columns("interaction_record")}
    assert columns == {
        "interaction_id",
        "participant_id",
        "activity_id",
        "sequence",
        "sender",
        "content",
        "created_at",
        "request_key",
    }
    assert inspect(conn).get_foreign_keys("interaction_record") == []
