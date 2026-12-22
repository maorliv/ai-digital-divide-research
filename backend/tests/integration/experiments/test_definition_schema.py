import json
import unicodedata
import uuid
from datetime import UTC, datetime

import pytest
from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import inspect, text
from sqlalchemy.exc import IntegrityError

NOW = datetime(2026, 1, 1, 12, 0, tzinfo=UTC)


def name_key(name: str) -> str:
    """Mirror of the service rule: casefold of the trimmed, NFC-normalized name."""
    return unicodedata.normalize("NFC", name.strip()).casefold()


@pytest.fixture
def conn(db_connection):
    """Schema built by the real migration inside the per-test rolled-back transaction."""
    cfg = Config("alembic.ini")
    cfg.attributes["connection"] = db_connection
    command.upgrade(cfg, "head")
    return db_connection


def _id() -> str:
    return str(uuid.uuid4())


def insert(conn, table: str, **values):
    values.setdefault("id", _id())
    values.setdefault("created_at", NOW)
    values.setdefault("updated_at", NOW)
    cols = ", ".join(values)
    params = ", ".join(f":{k}" for k in values)
    conn.execute(text(f"INSERT INTO {table} ({cols}) VALUES ({params})"), values)
    return values["id"]


def rejected(conn, table: str, **values) -> None:
    with pytest.raises(IntegrityError):
        with conn.begin_nested():
            insert(conn, table, **values)


def experiment(conn, **extra) -> str:
    return insert(conn, "experiments", name="E", revision=1, **extra)


def condition(conn, exp: str, key: str = "ai") -> str:
    return insert(
        conn,
        "conditions",
        experiment_id=exp,
        key=key,
        display_name=key,
        ai_access_allowed=(key == "ai"),
    )


def task(conn, exp: str, name: str = "T") -> str:
    return insert(
        conn,
        "tasks",
        experiment_id=exp,
        name=name,
        name_key=name_key(name),
        description="",
        task_type="plain_text",
        version=1,
    )


def variant(conn, exp: str, task_id: str, name: str = "V", content: str = "{}") -> str:
    return insert(
        conn,
        "task_variants",
        task_id=task_id,
        experiment_id=exp,
        name=name,
        name_key=name_key(name),
        instructions="",
        scenario="",
        content=content,
        version=1,
    )


def path(conn, exp: str, name: str = "P") -> str:
    return insert(
        conn,
        "execution_paths",
        experiment_id=exp,
        name=name,
        name_key=name_key(name),
        version=1,
    )


def activity(conn, exp: str, path_id: str, position: int = 1, **refs) -> str:
    return insert(
        conn,
        "activities",
        path_id=path_id,
        experiment_id=exp,
        position=position,
        **refs,
    )


def test_migration_has_single_head_and_creates_tables(conn):
    cfg = Config("alembic.ini")
    assert len(ScriptDirectory.from_config(cfg).get_heads()) == 1
    assert {
        "experiments",
        "conditions",
        "tasks",
        "task_variants",
        "execution_paths",
        "activities",
    } <= set(inspect(conn).get_table_names())


def test_valid_inserts_are_accepted(conn):
    exp = experiment(conn)
    cond = condition(conn, exp)
    condition(conn, exp, "no_ai")
    t = task(conn, exp)
    v = variant(conn, exp, t, content=json.dumps({"schema_version": 1}))
    p = path(conn, exp)
    activity(conn, exp, p, 1, task_variant_id=v, condition_id=cond)
    activity(conn, exp, p, 2)  # draft activity: null variant and condition


def test_activity_cannot_reference_other_experiments_rows(conn):
    exp, other = experiment(conn), experiment(conn)
    other_variant = variant(conn, other, task(conn, other))
    other_condition = condition(conn, other)
    p = path(conn, exp)
    rejected(
        conn, "activities", path_id=p, experiment_id=exp, position=1, task_variant_id=other_variant
    )
    rejected(
        conn, "activities", path_id=p, experiment_id=exp, position=1, condition_id=other_condition
    )
    other_path = path(conn, other)
    rejected(conn, "activities", path_id=other_path, experiment_id=exp, position=1)


def test_variant_must_match_its_tasks_experiment(conn):
    exp, other = experiment(conn), experiment(conn)
    t = task(conn, exp)
    rejected(
        conn,
        "task_variants",
        task_id=t,
        experiment_id=other,
        name="V",
        name_key="v",
        instructions="",
        scenario="",
        content="{}",
        version=1,
    )


@pytest.mark.parametrize("second", ["ABC", " abc ", "aBc"])
def test_task_and_path_names_unique_per_experiment_by_key(conn, second):
    exp = experiment(conn)
    task(conn, exp, "abc")
    path(conn, exp, "abc")
    with pytest.raises(IntegrityError):
        with conn.begin_nested():
            task(conn, exp, second)
    with pytest.raises(IntegrityError):
        with conn.begin_nested():
            path(conn, exp, second)


def test_names_differing_by_unicode_normalization_collide(conn):
    exp = experiment(conn)
    task(conn, exp, "caf\u00e9")  # precomposed
    with pytest.raises(IntegrityError):
        with conn.begin_nested():
            task(conn, exp, "cafe\u0301")  # decomposed


def test_same_task_name_in_two_experiments_is_accepted(conn):
    task(conn, experiment(conn), "same")
    task(conn, experiment(conn), "same")


def test_variant_names_unique_per_task_but_not_across_tasks(conn):
    exp = experiment(conn)
    t1, t2 = task(conn, exp, "t1"), task(conn, exp, "t2")
    variant(conn, exp, t1, "A")
    variant(conn, exp, t2, "A")  # P12: same name in another task
    with pytest.raises(IntegrityError):
        with conn.begin_nested():
            variant(conn, exp, t1, " a ")


def test_variant_content_must_be_json_object(conn):
    exp = experiment(conn)
    t = task(conn, exp)
    with pytest.raises(IntegrityError):
        with conn.begin_nested():
            variant(conn, exp, t, content="[]")


def test_condition_rules(conn):
    exp = experiment(conn)
    condition(conn, exp, "ai")
    with pytest.raises(IntegrityError):  # duplicate key
        with conn.begin_nested():
            condition(conn, exp, "ai")
    rejected(
        conn,
        "conditions",
        experiment_id=exp,
        key="third",
        display_name="x",
        ai_access_allowed=False,
    )
    rejected(
        conn, "conditions", experiment_id=exp, key="no_ai", display_name="x", ai_access_allowed=True
    )
    other = experiment(conn)
    rejected(
        conn, "conditions", experiment_id=other, key="ai", display_name="x", ai_access_allowed=False
    )
    condition(conn, exp, "no_ai")


def test_frozen_at_and_definition_ref_are_set_together(conn):
    rejected(conn, "experiments", name="E", revision=1, frozen_at=NOW)
    rejected(conn, "experiments", name="E", revision=1, definition_ref=_id())
    ref = _id()
    insert(conn, "experiments", name="E", revision=1, frozen_at=NOW, definition_ref=ref)
    rejected(conn, "experiments", name="E", revision=1, frozen_at=NOW, definition_ref=ref)


def test_position_must_be_positive(conn):
    exp = experiment(conn)
    p = path(conn, exp)
    rejected(conn, "activities", path_id=p, experiment_id=exp, position=0)


def test_reorder_in_one_transaction_does_not_collide(conn):
    exp = experiment(conn)
    p = path(conn, exp)
    a, b = activity(conn, exp, p, 1), activity(conn, exp, p, 2)
    with conn.begin_nested():
        conn.execute(text("UPDATE activities SET position = 2 WHERE id = :i"), {"i": a})
        conn.execute(text("UPDATE activities SET position = 1 WHERE id = :i"), {"i": b})
        conn.execute(text("SET CONSTRAINTS ALL IMMEDIATE"))
    with pytest.raises(IntegrityError):  # a real duplicate is still rejected at the check
        with conn.begin_nested():
            conn.execute(text("UPDATE activities SET position = 1 WHERE id = :i"), {"i": a})
            conn.execute(text("SET CONSTRAINTS ALL IMMEDIATE"))
