"""Runtime API fixtures. The `participants` and `experiments` providers are
contract-conforming fakes."""

from collections.abc import Iterator

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.clock import get_clock
from app.core.database import get_session
from app.main import app
from app.modules.runtime.router import get_experiments_gateway, get_participants_gateway
from tests.fakes.experiments import FakeExperiments
from tests.fakes.participants import FakeParticipants


@pytest.fixture
def session(db_connection) -> Iterator[Session]:
    cfg = Config("alembic.ini")
    cfg.attributes["connection"] = db_connection
    command.upgrade(cfg, "head")
    with Session(bind=db_connection, join_transaction_mode="create_savepoint") as db:
        yield db


@pytest.fixture
def participants(clock) -> FakeParticipants:
    return FakeParticipants(clock)


@pytest.fixture
def experiments() -> FakeExperiments:
    return FakeExperiments()


@pytest.fixture
def client(session, participants, experiments, clock) -> Iterator[TestClient]:
    app.dependency_overrides[get_session] = lambda: session
    app.dependency_overrides[get_participants_gateway] = lambda: participants
    app.dependency_overrides[get_experiments_gateway] = lambda: experiments
    app.dependency_overrides[get_clock] = lambda: clock
    yield TestClient(app, raise_server_exceptions=False)
    app.dependency_overrides.clear()
