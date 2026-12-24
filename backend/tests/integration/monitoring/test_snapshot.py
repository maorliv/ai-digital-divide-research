from datetime import UTC, datetime
from uuid import uuid4

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import sessionmaker

from app.core.clock import FixedClock
from app.modules.monitoring import gateways
from app.modules.monitoring.gateways import Failed, Ok, ProviderOp, Providers
from app.modules.monitoring.snapshot import PER_SOURCE_NOTE, read_snapshot


@pytest.fixture
def factory(engine):
    return sessionmaker(bind=engine, expire_on_commit=False)


@pytest.fixture
def clock():
    return FixedClock(datetime(2026, 1, 1, tzinfo=UTC))


@pytest.fixture
def committed_table(engine):
    """A real committed table so a second connection's commit is visible to later snapshots."""
    name = f"mon_snap_{uuid4().hex[:8]}"
    with engine.begin() as conn:
        conn.execute(text(f"CREATE TABLE {name} (id integer)"))
    yield name
    with engine.begin() as conn:
        conn.execute(text(f"DROP TABLE IF EXISTS {name}"))


def _op(call, source="src", **kw):
    return ProviderOp(source=source, call=call, **kw)


def _providers(**ops):
    names = (
        "list_participants get_definition_labels get_execution_path "
        "list_submissions get_progress list_interactions"
    ).split()
    return Providers(**{n: ops.get(n, _op(lambda *a, **k: [])) for n in names})


def test_snapshot_is_repeatable_read_and_read_only(factory, clock):  # IT-1
    with read_snapshot(factory, clock) as snap:
        assert snap.db.execute(text("SHOW transaction_isolation")).scalar() == "repeatable read"
        assert snap.db.execute(text("SHOW transaction_read_only")).scalar() == "on"
        assert snap.consistency == "shared_snapshot"
        assert snap.read_marker == clock.now()


def test_insert_inside_snapshot_fails(factory, clock, committed_table):  # IT-2
    with read_snapshot(factory, clock) as snap:
        with pytest.raises(DBAPIError):
            snap.db.execute(text(f"INSERT INTO {committed_table} VALUES (1)"))


def test_statement_timeout_is_applied(factory, clock):
    with read_snapshot(factory, clock, statement_timeout_ms=1234) as snap:
        assert snap.db.execute(text("SHOW statement_timeout")).scalar() == "1234ms"


def test_provider_read_leaves_transaction_untouched(factory, clock):  # IT-3
    def read(db):
        return db.execute(text("SELECT 1")).scalar()

    with read_snapshot(factory, clock) as snap:
        before = snap.db.get_transaction()
        out = gateways.list_participants(
            snap, _providers(list_participants=_op(lambda db, e: read(db))), "e"
        )
        assert out == Ok(1)
        assert snap.db.in_transaction()
        assert snap.db.get_transaction() is before
        assert snap.db.execute(text("SHOW transaction_isolation")).scalar() == "repeatable read"


def test_failing_statement_is_isolated_by_savepoint(factory, clock):  # IT-4
    def bad(db, pid):
        db.execute(text("SELECT 1/0"))

    p = _providers(get_progress=_op(bad), list_submissions=_op(lambda db, e, p: ["ok"]))
    with read_snapshot(factory, clock) as snap:
        assert gateways.get_progress(snap, p, "x") == Failed("provider_error")
        assert not snap.broken
        assert gateways.list_submissions(snap, p, "e") == Ok(["ok"])


def test_dropped_connection_marks_the_rest_unavailable(factory, clock, engine):  # IT-4
    calls = []
    p = _providers(
        get_progress=_op(lambda db, pid: db.execute(text("SELECT 1")).scalar()),
        list_submissions=_op(lambda db, e, p: calls.append(1)),
    )
    with read_snapshot(factory, clock) as snap:
        pid = snap.db.execute(text("SELECT pg_backend_pid()")).scalar()
        with engine.connect() as other:
            other.execution_options(isolation_level="AUTOCOMMIT").execute(
                text("SELECT pg_terminate_backend(:pid)"), {"pid": pid}
            )
        assert gateways.get_progress(snap, p, "x") == Failed("provider_error")
        assert snap.broken
        assert gateways.list_submissions(snap, p, "e") == Failed("snapshot_aborted")
        assert calls == []


def test_concurrent_commit_after_first_read_is_invisible_until_next_load(
    factory, clock, engine, committed_table
):  # IT-5
    count = text(f"SELECT count(*) FROM {committed_table}")
    p = _providers(
        get_progress=_op(lambda db, pid: db.execute(count).scalar()),
        list_submissions=_op(lambda db, e, p: db.execute(count).scalar()),
    )
    with read_snapshot(factory, clock) as snap:
        assert gateways.get_progress(snap, p, "x") == Ok(0)
        with engine.begin() as other:
            other.execute(text(f"INSERT INTO {committed_table} VALUES (1)"))
        assert gateways.list_submissions(snap, p, "e") == Ok(0)
    with read_snapshot(factory, clock) as snap:
        assert gateways.list_submissions(snap, p, "e") == Ok(1)


def test_per_source_fallback_is_labeled_with_note_and_own_markers(clock):  # IT-6
    sources = []
    p = _providers(
        get_progress=_op(lambda pid: sources.append("rt") or 1, source="runtime"),
        list_submissions=_op(lambda e, p: sources.append("rt2") or 2, source="runtime_subs"),
    )
    with read_snapshot(None, clock, shared=False) as snap:
        assert snap.consistency == "per_source"
        assert snap.db is None
        clock.set(datetime(2026, 1, 1, 0, 0, 5, tzinfo=UTC))
        assert gateways.get_progress(snap, p, "x") == Ok(1)
        clock.set(datetime(2026, 1, 1, 0, 0, 9, tzinfo=UTC))
        assert gateways.list_submissions(snap, p, "e") == Ok(2)
        assert snap.note == PER_SOURCE_NOTE
        assert snap.source_markers["runtime"] != snap.source_markers["runtime_subs"]
