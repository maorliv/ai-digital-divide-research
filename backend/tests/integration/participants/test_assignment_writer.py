import uuid
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from app.modules.experiments import errors as experiments_errors
from app.modules.participants import service
from app.modules.participants.errors import (
    AssignmentLocked,
    AssignmentNotSaved,
    ParticipantNotFound,
)
from tests.integration.participants.conftest import BASE, NOW

CONFIRMATION = "confirm-1"


def _assign(new_session, fake, clock, participant_id, path_id, **kwargs):
    kwargs.setdefault("confirmation", CONFIRMATION)
    with new_session() as session:
        return service.assign_path(session, fake, clock, participant_id, path_id, **kwargs)


def _put(client, participant_id, body):
    return client.put(f"{BASE}/participants/{participant_id}/assignment", json=body)


def test_first_assignment_freezes_in_the_same_transaction(db, new_session, fake, clock):
    seed = db.experiment()
    participant = db.participant(seed.experiment_id)

    state = _assign(new_session, fake, clock, participant, seed.path_ids[0])

    row = db.participant_row(participant)
    experiment = db.experiment_row(seed.experiment_id)
    assert state.status == "assigned"
    assert row.assigned_path_id == seed.path_ids[0]
    assert experiment.frozen_at is not None
    assert row.definition_ref == experiment.definition_ref
    assert row.assigned_at == NOW
    assert fake.commit_calls == 1


@pytest.mark.parametrize(
    "rejection",
    [
        experiments_errors.PathNotAssignable("PATH_HAS_NO_ACTIVITIES"),
        experiments_errors.ConfirmationStale(),
        experiments_errors.ConfirmationRequired(),
        experiments_errors.ExperimentBusy(),
    ],
)
def test_rejected_commit_leaves_assignment_and_freeze_untouched(
    db, new_session, fake, clock, rejection
):
    seed = db.experiment(frozen=False)
    participant = db.participant(seed.experiment_id)
    fake.reject = rejection

    with pytest.raises(type(rejection)):
        _assign(new_session, fake, clock, participant, seed.path_ids[0])

    assert db.participant_row(participant).assigned_path_id is None
    assert db.experiment_row(seed.experiment_id).frozen_at is None


def test_rejected_reassignment_keeps_previous_assignment_on_a_frozen_experiment(
    db, new_session, fake, clock
):
    seed = db.experiment(frozen=True)
    ref = db.experiment_row(seed.experiment_id).definition_ref
    participant = db.participant(seed.experiment_id, seed.path_ids[0], definition_ref=ref)
    fake.reject = experiments_errors.PathNotAssignable("REFERENCE_INVALID")

    with pytest.raises(experiments_errors.PathNotAssignable):
        _assign(new_session, fake, clock, participant, seed.path_ids[1])

    row = db.participant_row(participant)
    assert (row.assigned_path_id, row.definition_ref) == (seed.path_ids[0], ref)
    assert db.experiment_row(seed.experiment_id).definition_ref == ref


def test_failed_participant_write_rolls_back_the_freeze(db, new_session, fake, clock):
    # The fake skips its ownership check, so the freeze executes and the participant write then
    # violates the composite foreign key. Neither may survive.
    seed = db.experiment()
    other = db.experiment()
    participant = db.participant(seed.experiment_id)
    fake.skip_ownership_check = True
    # Freezes the experiment that owns the foreign path, which is the one under test.
    with pytest.raises(AssignmentNotSaved):
        _assign(new_session, fake, clock, participant, other.path_ids[0])

    assert db.participant_row(participant).assigned_path_id is None
    assert db.experiment_row(other.experiment_id).frozen_at is None


def test_path_of_another_experiment_is_refused_by_service_and_by_the_database(
    db, new_session, fake, clock
):
    seed = db.experiment()
    other = db.experiment()
    participant = db.participant(seed.experiment_id)

    with pytest.raises(experiments_errors.PathNotInExperiment):
        _assign(new_session, fake, clock, participant, other.path_ids[0])

    with pytest.raises(IntegrityError), db.engine.begin() as conn:
        conn.execute(
            text("UPDATE participants SET assigned_path_id = :p WHERE id = :i"),
            {"p": other.path_ids[0], "i": participant},
        )
    assert fake.commit_calls == 1


def test_reassignment_stores_the_returned_reference_and_never_the_old_one(
    db, new_session, fake, clock
):
    seed = db.experiment(frozen=True)
    current_ref = db.experiment_row(seed.experiment_id).definition_ref
    stale_ref = uuid.uuid4()
    participant = db.participant(seed.experiment_id, seed.path_ids[0], definition_ref=stale_ref)
    clock.set(NOW + timedelta(minutes=5))

    _assign(new_session, fake, clock, participant, seed.path_ids[1], confirmation=None)

    row = db.participant_row(participant)
    assert row.assigned_path_id == seed.path_ids[1]
    assert row.definition_ref == current_ref != stale_ref
    assert row.assigned_at == NOW + timedelta(minutes=5)


def test_repeating_the_current_path_writes_nothing_and_skips_experiments(
    db, new_session, fake, clock
):
    seed = db.experiment(frozen=True)
    ref = db.experiment_row(seed.experiment_id).definition_ref
    participant = db.participant(seed.experiment_id, seed.path_ids[0], definition_ref=ref)
    before = db.participant_row(participant)
    clock.set(NOW + timedelta(hours=1))

    state = _assign(new_session, fake, clock, participant, seed.path_ids[0], confirmation=None)

    assert state.status == "assigned"
    assert fake.commit_calls == 0
    assert db.participant_row(participant) == before


def test_experiments_is_called_exactly_once_per_real_write(db, new_session, fake, clock):
    seed = db.experiment()
    participant = db.participant(seed.experiment_id)

    _assign(new_session, fake, clock, participant, seed.path_ids[0])
    assert fake.commit_calls == 1
    _assign(new_session, fake, clock, participant, seed.path_ids[0])
    assert fake.commit_calls == 1
    _assign(new_session, fake, clock, participant, seed.path_ids[1], confirmation=None)
    assert fake.commit_calls == 2


def test_locked_participant_is_refused_before_the_precondition_is_read(
    db, new_session, fake, clock
):
    seed = db.experiment(frozen=True)
    participant = db.participant(seed.experiment_id, seed.path_ids[0], locked=True)
    stale = uuid.uuid4()

    with pytest.raises(AssignmentLocked):
        _assign(new_session, fake, clock, participant, seed.path_ids[1], expected_path_id=stale)
    # The same participant asked to take the path it already holds is still locked, not a no-op.
    with pytest.raises(AssignmentLocked):
        _assign(new_session, fake, clock, participant, seed.path_ids[0])
    assert fake.commit_calls == 0


def test_unknown_participant(db, new_session, fake, clock):
    seed = db.experiment()
    with pytest.raises(ParticipantNotFound):
        _assign(new_session, fake, clock, uuid.uuid4(), seed.path_ids[0])


# Preconditions over HTTP: omitted, explicit null, and a path identifier.


def test_omitted_precondition_is_unconditional(db, client):
    seed = db.experiment(frozen=True)
    participant = db.participant(seed.experiment_id, seed.path_ids[0])

    response = _put(client, participant, {"path_id": str(seed.path_ids[1])})

    assert response.status_code == 200, response.text
    assert db.participant_row(participant).assigned_path_id == seed.path_ids[1]


def test_null_precondition_means_unassigned_not_no_precondition(db, client, fake):
    seed = db.experiment(frozen=True)
    participant = db.participant(seed.experiment_id, seed.path_ids[0])

    response = _put(
        client, participant, {"path_id": str(seed.path_ids[1]), "expected_path_id": None}
    )

    assert response.status_code == 409
    assert response.json() == {"detail": {"code": "ASSIGNMENT_CHANGED"}}
    assert db.participant_row(participant).assigned_path_id == seed.path_ids[0]
    assert fake.commit_calls == 0


def test_null_precondition_assigns_an_unassigned_participant(db, client):
    seed = db.experiment()
    participant = db.participant(seed.experiment_id)

    response = _put(
        client,
        participant,
        {
            "path_id": str(seed.path_ids[0]),
            "expected_path_id": None,
            "confirmation": CONFIRMATION,
        },
    )

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["outcome"] == "assigned"
    assert body["observed_state"]["status"] == "assigned"
    assert body["observed_state"]["assigned_path_id"] == str(seed.path_ids[0])


def test_path_precondition_matches_or_conflicts(db, client):
    seed = db.experiment(frozen=True)
    participant = db.participant(seed.experiment_id, seed.path_ids[0])

    stale = _put(
        client,
        participant,
        {"path_id": str(seed.path_ids[1]), "expected_path_id": str(uuid.uuid4())},
    )
    current = _put(
        client,
        participant,
        {"path_id": str(seed.path_ids[1]), "expected_path_id": str(seed.path_ids[0])},
    )

    assert stale.status_code == 409
    assert stale.json() == {"detail": {"code": "ASSIGNMENT_CHANGED"}}
    assert current.status_code == 200
    assert db.participant_row(participant).assigned_path_id == seed.path_ids[1]


def test_stale_expected_value_still_succeeds_when_the_requested_state_holds(db, client, fake):
    seed = db.experiment(frozen=True)
    participant = db.participant(seed.experiment_id, seed.path_ids[1])

    response = _put(
        client,
        participant,
        {"path_id": str(seed.path_ids[1]), "expected_path_id": str(seed.path_ids[0])},
    )

    assert response.status_code == 200
    assert fake.commit_calls == 0


def test_locked_participant_gives_assignment_locked_before_the_precondition(db, client):
    seed = db.experiment(frozen=True)
    participant = db.participant(seed.experiment_id, seed.path_ids[0], locked=True)

    response = _put(
        client,
        participant,
        {"path_id": str(seed.path_ids[1]), "expected_path_id": str(uuid.uuid4())},
    )

    assert response.status_code == 409
    assert response.json() == {"detail": {"code": "ASSIGNMENT_LOCKED"}}


def test_refusals_relay_the_experiments_code_with_the_reason(db, client, fake):
    seed = db.experiment()
    participant = db.participant(seed.experiment_id)
    fake.reject = experiments_errors.PathNotAssignable("PATH_HAS_NO_ACTIVITIES")

    response = _put(client, participant, {"path_id": str(seed.path_ids[0])})

    assert response.status_code == 409
    assert response.json() == {
        "detail": {"code": "PATH_NOT_ASSIGNABLE", "reason_code": "PATH_HAS_NO_ACTIVITIES"}
    }


@pytest.mark.parametrize(
    ("confirmation", "code"),
    [(None, "CONFIRMATION_REQUIRED"), ("stale", "CONFIRMATION_STALE")],
)
def test_confirmation_rules_are_enforced_by_experiments(db, client, confirmation, code):
    seed = db.experiment()
    participant = db.participant(seed.experiment_id)
    body = {"path_id": str(seed.path_ids[0])}
    if confirmation is not None:
        body["confirmation"] = confirmation

    response = _put(client, participant, body)

    assert response.status_code == 409
    assert response.json() == {"detail": {"code": code}}
    assert db.experiment_row(seed.experiment_id).frozen_at is None


def test_unknown_participant_is_404(client, db):
    seed = db.experiment()
    response = _put(client, uuid.uuid4(), {"path_id": str(seed.path_ids[0])})
    assert response.status_code == 404
    assert response.json() == {"detail": {"code": "PARTICIPANT_NOT_FOUND"}}


@pytest.mark.parametrize(
    "body",
    [
        {},
        {"path_id": "not-a-uuid"},
        {"path_id": str(uuid.uuid4()), "expected_path_id": "nope"},
        {"path_id": str(uuid.uuid4()), "confirmation": ""},
        {"path_id": str(uuid.uuid4()), "confirmation": "x" * 513},
        {"path_id": str(uuid.uuid4()), "unknown": 1},
    ],
)
def test_request_validation_is_on_the_server(client, body):
    response = _put(client, uuid.uuid4(), body)
    assert response.status_code == 422


def test_malformed_participant_identifier_is_422(client):
    assert client.put(f"{BASE}/participants/x/assignment", json={}).status_code == 422
    assert client.delete(f"{BASE}/participants/x/assignment").status_code == 422


def test_assigned_at_comes_from_the_injectable_clock(db, new_session, fake, clock):
    seed = db.experiment()
    participant = db.participant(seed.experiment_id)
    moment = datetime(2030, 5, 6, 7, 8, tzinfo=UTC)
    clock.set(moment)

    _assign(new_session, fake, clock, participant, seed.path_ids[0])

    row = db.participant_row(participant)
    assert row.assigned_at == moment
    assert row.updated_at == moment
