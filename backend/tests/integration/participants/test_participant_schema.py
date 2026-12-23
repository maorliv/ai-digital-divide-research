import uuid
from datetime import UTC, datetime

import pytest
from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import inspect, text
from sqlalchemy.exc import IntegrityError

NOW = datetime(2026, 1, 1, 12, 0, tzinfo=UTC)


@pytest.fixture
def conn(db_connection):
    cfg = Config("alembic.ini")
    cfg.attributes["connection"] = db_connection
    command.upgrade(cfg, "head")
    return db_connection


def _insert(conn, table, **values):
    values.setdefault("id", str(uuid.uuid4()))
    values.setdefault("created_at", NOW)
    values.setdefault("updated_at", NOW)
    cols = ", ".join(values)
    params = ", ".join(f":{k}" for k in values)
    conn.execute(text(f"INSERT INTO {table} ({cols}) VALUES ({params})"), values)
    return values["id"]


def _experiment(conn):
    return _insert(conn, "experiments", name="E", revision=1)


def _path(conn, exp, key="p"):
    return _insert(conn, "execution_paths", experiment_id=exp, name=key, name_key=key, version=1)


def _participant(conn, exp, **extra):
    extra.setdefault("code", f"{uuid.uuid4().int % 10**6:06d}")
    extra.setdefault("creation_request_id", str(uuid.uuid4()))
    return _insert(conn, "participants", experiment_id=exp, **extra)


def _rejected(conn, exp, **extra):
    with pytest.raises(IntegrityError):
        with conn.begin_nested():
            _participant(conn, exp, **extra)


def test_single_head_and_table_created(conn):
    cfg = Config("alembic.ini")
    assert len(ScriptDirectory.from_config(cfg).get_heads()) == 1
    assert "participants" in inspect(conn).get_table_names()


def test_valid_unassigned_and_assigned_rows_are_accepted(conn):
    exp = _experiment(conn)
    path = _path(conn, exp)
    _participant(conn, exp)
    _participant(
        conn, exp, assigned_path_id=path, definition_ref=str(uuid.uuid4()), assigned_at=NOW
    )
    _participant(
        conn,
        exp,
        assigned_path_id=path,
        definition_ref=str(uuid.uuid4()),
        assigned_at=NOW,
        locked_at=NOW,
    )


def test_duplicate_code_rejected(conn):
    exp = _experiment(conn)
    _participant(conn, exp, code="123456")
    _rejected(conn, exp, code="123456")


@pytest.mark.parametrize("code", ["12345a", "12345", "1234567890123", "??????", " 12345", ""])
def test_bad_code_format_rejected(conn, code):
    _rejected(conn, _experiment(conn), code=code)


@pytest.mark.parametrize("code", ["000001", "123456789012"])
def test_code_length_bounds_accepted(conn, code):
    _participant(conn, _experiment(conn), code=code)


def test_path_without_reference_rejected(conn):
    exp = _experiment(conn)
    _rejected(conn, exp, assigned_path_id=_path(conn, exp), assigned_at=NOW)


def test_reference_without_path_rejected(conn):
    _rejected(conn, _experiment(conn), definition_ref=str(uuid.uuid4()), assigned_at=NOW)


def test_path_without_assignment_time_rejected(conn):
    exp = _experiment(conn)
    _rejected(conn, exp, assigned_path_id=_path(conn, exp), definition_ref=str(uuid.uuid4()))


def test_lock_without_path_rejected(conn):
    _rejected(conn, _experiment(conn), locked_at=NOW)


def test_null_experiment_rejected(conn):
    with pytest.raises(IntegrityError):
        with conn.begin_nested():
            _insert(
                conn,
                "participants",
                code="111111",
                creation_request_id=str(uuid.uuid4()),
            )


def test_unknown_experiment_rejected(conn):
    _rejected(conn, str(uuid.uuid4()))


def test_path_of_another_experiment_rejected(conn):
    exp_a, exp_b = _experiment(conn), _experiment(conn)
    _rejected(
        conn,
        exp_a,
        assigned_path_id=_path(conn, exp_b),
        definition_ref=str(uuid.uuid4()),
        assigned_at=NOW,
    )


def test_request_id_unique_per_experiment_only(conn):
    exp_a, exp_b = _experiment(conn), _experiment(conn)
    request = str(uuid.uuid4())
    _participant(conn, exp_a, creation_request_id=request)
    _rejected(conn, exp_a, creation_request_id=request)
    _participant(conn, exp_b, creation_request_id=request)


def test_definition_ref_has_no_foreign_key(conn):
    fks = inspect(conn).get_foreign_keys("participants")
    assert all("definition_ref" not in fk["constrained_columns"] for fk in fks)


def test_one_assignment_column_set_per_participant(conn):
    cols = {c["name"] for c in inspect(conn).get_columns("participants")}
    assert {"assigned_path_id", "definition_ref", "assigned_at", "locked_at"} <= cols
    assert not {"name", "email", "phone", "notes", "consent_at"} & cols
