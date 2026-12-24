"""Combined creation against the real `experiments.service` (S02-B03).

The fake is enough for most cases. This one test shows that the creation step, the explicit
expected null and the real freeze and reference of Experiments work together.
"""

import uuid
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.clock import FixedClock, get_clock
from app.core.database import get_session
from app.main import app
from tests.integration.experiments.test_assignment_preview import _path, _setup
from tests.integration.participants.conftest import BASE, NOW


@pytest.fixture
def real_client(new_session, clock: FixedClock) -> Iterator[TestClient]:
    """No Experiments override: `get_experiments_service` resolves the real module."""

    def _session() -> Iterator[Session]:
        session = new_session()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_session] = _session
    app.dependency_overrides[get_clock] = lambda: clock
    yield TestClient(app, raise_server_exceptions=False)
    app.dependency_overrides.clear()


def _stored(db, experiment_id):
    with db.engine.connect() as conn:
        participants = conn.execute(
            text("SELECT * FROM participants WHERE experiment_id = :e"), {"e": experiment_id}
        ).all()
    return db.experiment_row(experiment_id), participants


def test_combined_creation_with_the_real_experiments_service(db, real_client):
    client = real_client
    experiment, variant, _, conditions = _setup(client)
    path = _path(
        client, experiment, "a", [{"task_variant_id": variant, "condition_id": conditions["ai"]}]
    )
    url = f"{BASE}/experiments/{experiment}/participants"
    preview = client.get(f"{BASE}/experiments/{experiment}/assignment-preview").json()
    assert preview["frozen"] is False
    request_id = str(uuid.uuid4())

    # Without the confirmation the real commit refuses, and the participant is kept.
    refused = client.post(url, json={"request_id": request_id, "path_id": path})
    assert refused.status_code == 201, refused.text
    assert refused.json()["assignment"]["outcome"] == "refused"
    assert refused.json()["assignment"]["code"] == "CONFIRMATION_REQUIRED"
    row, participants = _stored(db, experiment)
    assert row.frozen_at is None and len(participants) == 1
    assert participants[0].assigned_path_id is None

    # A new submission with the confirmation assigns and freezes in one commit.
    body = {"request_id": str(uuid.uuid4()), "path_id": path}
    body["confirmation"] = preview["confirmation"]
    created = client.post(url, json=body)
    assert created.status_code == 201, created.text
    assert created.json()["assignment"] == {
        "outcome": "assigned",
        "code": None,
        "reason_code": None,
    }
    row, participants = _stored(db, experiment)
    assigned = next(p for p in participants if str(p.id) == created.json()["participant_id"])
    assert row.frozen_at is not None
    assert assigned.assigned_path_id == uuid.UUID(path)
    assert assigned.definition_ref == row.definition_ref
    assert assigned.assigned_at == NOW

    # The replay of the first request changes nothing, although the experiment is now frozen.
    replay = client.post(url, json={"request_id": request_id, "path_id": path})
    assert replay.status_code == 200 and replay.json()["replayed"] is True
    assert replay.json()["assignment"] is None
    after_row, after_participants = _stored(db, experiment)
    assert after_row == row
    assert sorted(after_participants, key=lambda p: p.id) == sorted(
        participants, key=lambda p: p.id
    )
