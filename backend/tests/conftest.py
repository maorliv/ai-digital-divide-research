import os
from collections.abc import Iterator
from datetime import UTC, datetime

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Connection, make_url
from sqlalchemy.orm import Session

from app.core.clock import FixedClock

DEFAULT_TEST_URL = "postgresql+psycopg://ai_divide:change-me@localhost:5432/ai_divide_test"


def _ensure_database(url: str) -> None:
    parsed = make_url(url)
    admin = create_engine(parsed.set(database="postgres"), isolation_level="AUTOCOMMIT")
    with admin.connect() as conn:
        exists = conn.execute(
            text("SELECT 1 FROM pg_database WHERE datname = :n"), {"n": parsed.database}
        ).scalar()
        if not exists:
            conn.execute(text(f'CREATE DATABASE "{parsed.database}"'))
    admin.dispose()


@pytest.fixture(scope="session")
def test_database_url() -> str:
    url = os.environ.get("TEST_DATABASE_URL", DEFAULT_TEST_URL)
    _ensure_database(url)
    return url


@pytest.fixture(scope="session")
def engine(test_database_url: str):
    eng = create_engine(test_database_url)
    yield eng
    eng.dispose()


@pytest.fixture
def db_connection(engine) -> Iterator[Connection]:
    """A connection whose outer transaction is rolled back after each test."""
    with engine.connect() as conn:
        outer = conn.begin()
        try:
            yield conn
        finally:
            outer.rollback()


@pytest.fixture
def db_session(db_connection: Connection) -> Iterator[Session]:
    # Session commits only release savepoints, so nothing outlives the test.
    with Session(bind=db_connection, join_transaction_mode="create_savepoint") as session:
        yield session


@pytest.fixture
def clock() -> FixedClock:
    return FixedClock(datetime(2026, 1, 1, 12, 0, tzinfo=UTC))


@pytest.fixture
def synthetic_participant_codes() -> list[str]:
    """Synthetic data only; no real participant identifiers (V1 rule)."""
    return [f"SYN-{i:03d}" for i in range(1, 4)]
