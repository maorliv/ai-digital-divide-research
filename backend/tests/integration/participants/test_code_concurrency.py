import threading
import uuid
from datetime import UTC, datetime

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from app.modules.participants.codes import insert_with_code

NOW = datetime(2026, 1, 1, 12, 0, tzinfo=UTC)
THREADS = 8


@pytest.fixture
def disposable_engine(test_database_url):
    """A committed-schema database that only this test uses, dropped afterwards."""
    parsed = make_url(test_database_url)
    name = f"{parsed.database}_codes_{uuid.uuid4().hex[:8]}"
    admin = create_engine(parsed.set(database="postgres"), isolation_level="AUTOCOMMIT")
    with admin.connect() as c:
        c.execute(text(f'CREATE DATABASE "{name}"'))
    engine = create_engine(parsed.set(database=name))
    try:
        yield engine
    finally:
        engine.dispose()
        with admin.connect() as c:
            c.execute(text(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)'))
        admin.dispose()


def _migrate(engine, target, *, down=False):
    cfg = Config("alembic.ini")
    with engine.begin() as conn:
        cfg.attributes["connection"] = conn
        (command.downgrade if down else command.upgrade)(cfg, target)


def test_upgrade_downgrade_upgrade(disposable_engine):
    _migrate(disposable_engine, "head")
    _migrate(disposable_engine, "0002", down=True)
    with disposable_engine.connect() as c:
        assert c.execute(text("SELECT to_regclass('participants')")).scalar() is None
    _migrate(disposable_engine, "head")
    with disposable_engine.connect() as c:
        assert c.execute(text("SELECT to_regclass('participants')")).scalar() is not None


def test_concurrent_creations_get_distinct_codes(disposable_engine):
    _migrate(disposable_engine, "head")
    exp = uuid.uuid4()
    with disposable_engine.begin() as c:
        c.execute(
            text(
                "INSERT INTO experiments (id, name, revision, created_at, updated_at)"
                " VALUES (:i, 'E', 1, :n, :n)"
            ),
            {"i": exp, "n": NOW},
        )
    barrier = threading.Barrier(THREADS)
    codes: list[str | None] = []
    errors: list[BaseException] = []

    def worker(index: int) -> None:
        # Every thread first draws the same code, so all but one must collide and redraw.
        draws = iter([5, 1000 + index])
        try:
            with Session(disposable_engine) as session:
                barrier.wait(timeout=10)
                values = {
                    "id": uuid.uuid4(),
                    "experiment_id": exp,
                    "creation_request_id": uuid.uuid4(),
                    "created_at": NOW,
                    "updated_at": NOW,
                }
                codes.append(insert_with_code(session, values, lambda n: next(draws)))
                session.commit()
        except BaseException as error:  # noqa: BLE001 - collected and asserted below
            errors.append(error)

    threads = [threading.Thread(target=worker, args=(i,)) for i in range(THREADS)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert not errors
    assert len(codes) == THREADS and len(set(codes)) == THREADS
