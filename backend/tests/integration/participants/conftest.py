import itertools
import uuid
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from datetime import UTC, datetime

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import Engine, create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session, sessionmaker

from app.core.clock import FixedClock, get_clock
from app.core.database import get_session
from app.main import app
from app.modules.participants.experiments_seam import get_experiments_service
from tests.fakes.experiments_service import FakeCommitExperiments

BASE = "/api/v1/researcher"
NOW = datetime(2026, 1, 1, 12, 0, tzinfo=UTC)
# Distinct participant codes. Random ones collided on the unique constraint now and then.
_codes = itertools.count(700_000)


@pytest.fixture(scope="module")
def committed_engine(test_database_url: str) -> Iterator[Engine]:
    """A throwaway committed database shared by one module; tests seed unique rows."""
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
def new_session(committed_engine: Engine) -> Iterator[Callable[[], Session]]:
    """Each call is a new session on its own connection, as a new request would be."""
    opened: list[Session] = []

    def factory() -> Session:
        session = sessionmaker(bind=committed_engine, expire_on_commit=False)()
        opened.append(session)
        return session

    yield factory
    for session in opened:
        session.close()


@pytest.fixture
def fake() -> FakeCommitExperiments:
    return FakeCommitExperiments()


@pytest.fixture
def clock() -> FixedClock:
    return FixedClock(NOW)


@pytest.fixture
def client(new_session, fake: FakeCommitExperiments, clock: FixedClock) -> Iterator[TestClient]:
    def _session() -> Iterator[Session]:
        session = new_session()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_session] = _session
    app.dependency_overrides[get_experiments_service] = lambda: fake
    app.dependency_overrides[get_clock] = lambda: clock
    yield TestClient(app, raise_server_exceptions=False)
    app.dependency_overrides.clear()


@dataclass
class Seed:
    experiment_id: uuid.UUID
    path_ids: list[uuid.UUID]


class Db:
    """Direct seeding and reads on fresh connections, independent of the code under test."""

    def __init__(self, engine: Engine) -> None:
        self.engine = engine

    def experiment(self, paths: int = 2, frozen: bool = False) -> Seed:
        experiment_id = uuid.uuid4()
        ref = uuid.uuid4() if frozen else None
        with self.engine.begin() as conn:
            conn.execute(
                text(
                    "INSERT INTO experiments (id, name, revision, created_at, updated_at,"
                    " frozen_at, definition_ref) VALUES (:i, 'E', 1, :n, :n, :f, :r)"
                ),
                {"i": experiment_id, "n": NOW, "f": NOW if frozen else None, "r": ref},
            )
            path_ids = []
            for index in range(paths):
                path_id = uuid.uuid4()
                path_ids.append(path_id)
                conn.execute(
                    text(
                        "INSERT INTO execution_paths (id, experiment_id, name, name_key,"
                        " version, created_at, updated_at)"
                        " VALUES (:i, :e, :k, :k, 1, :n, :n)"
                    ),
                    {"i": path_id, "e": experiment_id, "k": f"p{index}", "n": NOW},
                )
        return Seed(experiment_id, path_ids)

    def participant(
        self,
        experiment_id: uuid.UUID,
        path_id: uuid.UUID | None = None,
        *,
        locked: bool = False,
        definition_ref: uuid.UUID | None = None,
    ) -> uuid.UUID:
        participant_id = uuid.uuid4()
        with self.engine.begin() as conn:
            code = f"{next(_codes):06d}"
            conn.execute(
                text(
                    "INSERT INTO participants (id, experiment_id, code, assigned_path_id,"
                    " definition_ref, assigned_at, locked_at, creation_request_id,"
                    " created_at, updated_at) VALUES (:i, :e, :c, :p, :r, :a, :l, :q, :n, :n)"
                ),
                {
                    "i": participant_id,
                    "e": experiment_id,
                    "c": code,
                    "p": path_id,
                    "r": (definition_ref or uuid.uuid4()) if path_id else None,
                    "a": NOW if path_id else None,
                    "l": NOW if locked else None,
                    "q": uuid.uuid4(),
                    "n": NOW,
                },
            )
        return participant_id

    def participant_row(self, participant_id: uuid.UUID):
        with self.engine.connect() as conn:
            return conn.execute(
                text("SELECT * FROM participants WHERE id = :i"), {"i": participant_id}
            ).one()

    def experiment_row(self, experiment_id: uuid.UUID):
        with self.engine.connect() as conn:
            return conn.execute(
                text("SELECT * FROM experiments WHERE id = :i"), {"i": experiment_id}
            ).one()

    def lock(self, participant_id: uuid.UUID) -> None:
        with self.engine.begin() as conn:
            conn.execute(
                text("UPDATE participants SET locked_at = :n WHERE id = :i"),
                {"n": NOW, "i": participant_id},
            )

    def set_path(self, participant_id: uuid.UUID, path_id: uuid.UUID | None) -> None:
        with self.engine.begin() as conn:
            conn.execute(
                text(
                    "UPDATE participants SET assigned_path_id = :p, definition_ref = :r,"
                    " assigned_at = :a WHERE id = :i"
                ),
                {
                    "p": path_id,
                    "r": uuid.uuid4() if path_id else None,
                    "a": NOW if path_id else None,
                    "i": participant_id,
                },
            )


@pytest.fixture
def db(committed_engine: Engine) -> Db:
    return Db(committed_engine)
