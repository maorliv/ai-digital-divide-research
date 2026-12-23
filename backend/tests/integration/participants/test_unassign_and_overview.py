import uuid
from datetime import UTC, datetime

import pytest

from app.modules.experiments import errors as experiments_errors
from app.modules.participants.service import derive_status
from tests.fakes.experiments_service import FakeIssue, FakePath, FakePreview
from tests.integration.participants.conftest import BASE

CONFIRMATION = "confirm-1"


def _url(participant_id) -> str:
    return f"{BASE}/participants/{participant_id}/assignment"


def _delete(client, participant_id, body=None):
    if body is None:
        return client.delete(_url(participant_id))
    return client.request("DELETE", _url(participant_id), json=body)


def test_unassign_keeps_the_record_and_the_freeze(db, client, fake):
    seed = db.experiment(frozen=True)
    participant = db.participant(seed.experiment_id, seed.path_ids[0])
    before = db.participant_row(participant)
    experiment_before = db.experiment_row(seed.experiment_id)

    response = _delete(client, participant)

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["outcome"] == "unassigned"
    assert body["observed_state"]["status"] == "unassigned"
    row = db.participant_row(participant)
    assert (row.assigned_path_id, row.definition_ref, row.assigned_at) == (None, None, None)
    assert (row.code, row.experiment_id, row.id) == (before.code, before.experiment_id, before.id)
    # Removing the last assignment leaves the experiment frozen, and Experiments is not called.
    assert db.experiment_row(seed.experiment_id) == experiment_before
    assert fake.commit_calls == 0


def test_assigning_after_unassignment_follows_the_normal_path(db, client, fake):
    seed = db.experiment()
    participant = db.participant(seed.experiment_id)
    first = client.put(
        _url(participant), json={"path_id": str(seed.path_ids[0]), "confirmation": CONFIRMATION}
    )
    assert first.status_code == 200, first.text
    assert _delete(client, participant).status_code == 200

    again = client.put(_url(participant), json={"path_id": str(seed.path_ids[1])})

    assert again.status_code == 200, again.text
    row = db.participant_row(participant)
    assert row.assigned_path_id == seed.path_ids[1]
    assert row.definition_ref == db.experiment_row(seed.experiment_id).definition_ref
    assert fake.commit_calls == 2


def test_locked_participant_refuses_removal(db, client):
    seed = db.experiment(frozen=True)
    participant = db.participant(seed.experiment_id, seed.path_ids[0], locked=True)

    response = _delete(client, participant, {"expected_path_id": str(seed.path_ids[0])})

    assert response.status_code == 409
    assert response.json() == {"detail": {"code": "ASSIGNMENT_LOCKED"}}
    assert db.participant_row(participant).assigned_path_id == seed.path_ids[0]


def test_unassigning_an_unassigned_participant_is_a_success_no_op(db, client):
    seed = db.experiment()
    participant = db.participant(seed.experiment_id)
    before = db.participant_row(participant)

    # Even a stale expected value succeeds because the requested state already holds.
    response = _delete(client, participant, {"expected_path_id": str(seed.path_ids[0])})

    assert response.status_code == 200
    assert response.json()["observed_state"]["status"] == "unassigned"
    assert db.participant_row(participant) == before


@pytest.mark.parametrize(
    ("body", "status_code"),
    [
        (None, 200),
        ({}, 200),
        ({"expected_path_id": "current"}, 200),
        ({"expected_path_id": None}, 409),
        ({"expected_path_id": "other"}, 409),
    ],
)
def test_unassign_uses_the_same_three_state_precondition(db, client, body, status_code):
    seed = db.experiment(frozen=True)
    participant = db.participant(seed.experiment_id, seed.path_ids[0])
    if body and body.get("expected_path_id") == "current":
        body = {"expected_path_id": str(seed.path_ids[0])}
    elif body and body.get("expected_path_id") == "other":
        body = {"expected_path_id": str(seed.path_ids[1])}

    response = _delete(client, participant, body)

    assert response.status_code == status_code
    if status_code == 409:
        assert response.json() == {"detail": {"code": "ASSIGNMENT_CHANGED"}}
        assert db.participant_row(participant).assigned_path_id == seed.path_ids[0]


def test_unassign_validates_body_and_unknown_participant(db, client):
    seed = db.experiment()
    participant = db.participant(seed.experiment_id)
    assert _delete(client, participant, {"expected_path_id": "nope"}).status_code == 422
    assert _delete(client, participant, {"unknown": 1}).status_code == 422
    missing = _delete(client, uuid.uuid4())
    assert missing.status_code == 404
    assert missing.json() == {"detail": {"code": "PARTICIPANT_NOT_FOUND"}}


# Derived status and the overview.


def test_status_derivation_for_every_field_combination() -> None:
    path, moment = uuid.uuid4(), datetime(2026, 1, 1, tzinfo=UTC)
    assert derive_status(None, None) == "unassigned"
    assert derive_status(path, None) == "assigned"
    assert derive_status(path, moment) == "locked"
    # A lock without a path is excluded by a CHECK constraint; the lock still wins.
    assert derive_status(None, moment) == "locked"


def _preview(seed, frozen: bool) -> FakePreview:
    return FakePreview(
        experiment_id=seed.experiment_id,
        frozen=frozen,
        confirmation="must-not-leak",
        paths=[
            FakePath(seed.path_ids[0], "p0", True, []),
            FakePath(seed.path_ids[1], "p1", False, [FakeIssue("PATH_HAS_NO_ACTIVITIES")]),
        ],
    )


def _all_keys(node) -> set[str]:
    if isinstance(node, dict):
        return set(node) | {key for value in node.values() for key in _all_keys(value)}
    if isinstance(node, list):
        return {key for value in node for key in _all_keys(value)}
    return set()


def test_overview_lists_the_roster_with_derived_status_and_no_lock_or_confirmation(
    db, client, fake
):
    seed = db.experiment(frozen=True)
    fake.preview = _preview(seed, frozen=True)
    unassigned = db.participant(seed.experiment_id)
    assigned = db.participant(seed.experiment_id, seed.path_ids[0])
    locked = db.participant(seed.experiment_id, seed.path_ids[1], locked=True)
    other = db.experiment()
    db.participant(other.experiment_id)

    response = client.get(f"{BASE}/experiments/{seed.experiment_id}/participant-overview")

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["experiment_id"] == str(seed.experiment_id)
    assert body["frozen"] is True
    assert [p["path_name"] for p in body["paths"]] == ["p0", "p1"]
    assert body["paths"][1]["issues"][0]["reason_code"] == "PATH_HAS_NO_ACTIVITIES"
    by_id = {p["participant_id"]: p for p in body["participants"]}
    assert set(by_id) == {str(unassigned), str(assigned), str(locked)}
    assert by_id[str(unassigned)]["status"] == "unassigned"
    assert by_id[str(unassigned)]["assigned_path_id"] is None
    assert by_id[str(unassigned)]["assigned_at"] is None
    assert by_id[str(assigned)]["status"] == "assigned"
    assert by_id[str(assigned)]["assigned_path_id"] == str(seed.path_ids[0])
    assert by_id[str(locked)]["status"] == "locked"
    for entry in body["participants"]:
        assert {"participant_id", "code", "created_at"} <= set(entry)
    forbidden = {"locked_at", "confirmation", "definition_ref", "started", "started_at"}
    assert not forbidden & _all_keys(body)
    assert "must-not-leak" not in response.text


def test_overview_of_an_unfrozen_experiment_with_no_participants(db, client, fake):
    seed = db.experiment()
    fake.preview = _preview(seed, frozen=False)

    body = client.get(f"{BASE}/experiments/{seed.experiment_id}/participant-overview").json()

    assert body["frozen"] is False
    assert body["participants"] == []


def test_busy_overview_returns_409_with_no_data(db, client, fake):
    seed = db.experiment()
    fake.raises = experiments_errors.ExperimentBusy()

    response = client.get(f"{BASE}/experiments/{seed.experiment_id}/participant-overview")

    assert response.status_code == 409
    assert response.json() == {"detail": {"code": "EXPERIMENT_BUSY"}}


def test_unknown_experiment_overview_is_404_and_never_an_empty_roster(client, fake):
    fake.raises = experiments_errors.ExperimentNotFound()

    response = client.get(f"{BASE}/experiments/{uuid.uuid4()}/participant-overview")

    assert response.status_code == 404
    assert response.json() == {"detail": {"code": "EXPERIMENT_NOT_FOUND"}}
