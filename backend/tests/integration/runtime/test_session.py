"""`GET /session` and the stage model (Spec 03, task 2.2; Requirements 2.1, 2.9, 2.11).

The start sequence is not built yet, so the participation rows that it will create are
inserted directly into the Runtime tables.
"""

import hashlib
import uuid
from datetime import timedelta

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.ids import EntityId, new_id
from app.modules.runtime.models import ActivityProgress, Participation, Submission
from tests.fakes.participants import FakeParticipants

ENTRY = "/api/v1/runtime/entry"
SESSION = "/api/v1/runtime/session"
CODE = "SYN-001"
SESSION_FIELDS = {"stage", "current_activity_id", "position", "total", "activity_state"}
BOOTSTRAP = {
    "stage": "ready_to_start",
    "current_activity_id": None,
    "position": None,
    "total": None,
    "activity_state": None,
}
EARLIER_OUTPUT = "earlier activity raw output"
EARLIER_PARTIAL = "earlier activity partial output"
CURRENT_PARTIAL = "current activity partial output"


def _enter(client, participants: FakeParticipants) -> tuple[EntityId, str]:
    participant_id = participants.add_participant(CODE)
    participants.assign(participant_id, uuid.uuid4(), uuid.uuid4(), uuid.uuid4())
    response = client.post(ENTRY, json={"participant_code": CODE})
    assert response.status_code == 200
    return participant_id, response.json()["credential"]


def _get_session(client, credential: str, **params: str) -> dict:
    response = client.get(SESSION, headers={"Authorization": f"Bearer {credential}"}, params=params)
    assert response.status_code == 200
    return response.json()


def _seed(
    session: Session, clock, participant_id: EntityId, states: list[str], *, finished=False
) -> list[ActivityProgress]:
    """Insert a locked participation with one activity row per state, in position order."""
    now = clock.now()
    participation = Participation(
        participant_id=participant_id,
        experiment_id=new_id(),
        path_id=new_id(),
        definition_ref=new_id(),
        locked_at=now,
        session_finished_at=now + timedelta(hours=1) if finished else None,
    )
    session.add(participation)
    session.flush()
    rows = []
    for position, state in enumerate(states, start=1):
        started = now + timedelta(minutes=position) if state != "not_started" else None
        ended = started + timedelta(seconds=30) if state == "completed" else None
        rows.append(
            ActivityProgress(
                participation_id=participation.id,
                activity_id=new_id(),
                position=position,
                task_id=new_id(),
                task_variant_id=new_id(),
                condition_id=new_id(),
                ai_access_allowed=False,
                state=state,
                started_at=started,
                ended_at=ended,
                duration_ms=30_000 if ended else None,
            )
        )
    session.add_all(rows)
    session.flush()
    return rows


def _measurements(session: Session) -> list[tuple]:
    session.expire_all()
    return [
        tuple(row)
        for row in session.execute(
            select(
                ActivityProgress.activity_id,
                ActivityProgress.state,
                ActivityProgress.started_at,
                ActivityProgress.ended_at,
                ActivityProgress.duration_ms,
            ).order_by(ActivityProgress.position)
        )
    ]


def test_restoration_after_a_refresh_returns_the_same_state_without_resetting_measurement(
    client, participants, session, clock
):
    participant_id, credential = _enter(client, participants)
    rows = _seed(session, clock, participant_id, ["completed", "in_progress", "not_started"])
    expected = {
        "stage": "in_progress",
        "current_activity_id": str(rows[1].activity_id),
        "position": 2,
        "total": 3,
        "activity_state": "in_progress",
    }
    before = _measurements(session)

    assert _get_session(client, credential) == expected
    # A refresh: time passes, the tab reloads with the kept credential, and a participant
    # who lost the credential enters again.
    clock.set(clock.now() + timedelta(minutes=10))
    assert _get_session(client, credential) == expected
    second_entry = client.post(ENTRY, json={"participant_code": CODE}).json()
    assert second_entry["session"] == expected
    assert _get_session(client, second_entry["credential"]) == expected

    assert _measurements(session) == before
    assert participants.calls["lock_assignment"] == 0


def test_the_position_comes_from_persisted_states_and_not_from_client_input(
    client, participants, session, clock
):
    participant_id, credential = _enter(client, participants)
    rows = _seed(session, clock, participant_id, ["completed", "in_progress", "not_started"])
    state = _get_session(
        client, credential, position="1", current_activity_id=str(rows[2].activity_id)
    )
    assert state["current_activity_id"] == str(rows[1].activity_id)
    assert state["position"] == 2


def test_the_bootstrap_state_starts_no_clock_and_creates_nothing(client, participants, session):
    _, credential = _enter(client, participants)
    assert _get_session(client, credential) == BOOTSTRAP
    assert session.scalar(select(Participation)) is None
    assert session.scalar(select(ActivityProgress)) is None
    assert participants.calls["lock_assignment"] == 0


def test_a_ready_to_start_session_starts_no_clock(
    client, participants, experiments, session, clock
):
    participant_id, credential = _enter(client, participants)
    rows = _seed(session, clock, participant_id, ["completed", "not_started"])
    before = _measurements(session)

    clock.set(clock.now() + timedelta(minutes=5))
    assert _get_session(client, credential) == {
        "stage": "ready_to_start",
        "current_activity_id": str(rows[1].activity_id),
        "position": 2,
        "total": 2,
        "activity_state": "not_started",
    }
    assert _measurements(session) == before
    assert _measurements(session)[1][1:3] == ("not_started", None)
    assert experiments.calls["get_task_variant_content"] == 0


def test_finished_is_derived_from_session_finished_at(client, participants, session, clock):
    participant_id, credential = _enter(client, participants)
    _seed(session, clock, participant_id, ["completed", "completed"], finished=True)
    assert _get_session(client, credential) == {
        "stage": "finished",
        "current_activity_id": None,
        "position": None,
        "total": 2,
        "activity_state": None,
    }


def test_confirmed_activities_without_a_finish_value_are_not_finished(
    client, participants, session, clock
):
    participant_id, credential = _enter(client, participants)
    _seed(session, clock, participant_id, ["completed", "completed"])
    assert _get_session(client, credential)["stage"] == "blocked"


@pytest.mark.parametrize("terminal", ["timed_out", "incomplete", "failed"])
def test_a_non_completed_terminal_candidate_is_blocked(
    client, participants, session, clock, terminal
):
    participant_id, credential = _enter(client, participants)
    rows = _seed(session, clock, participant_id, ["completed", terminal, "not_started"])
    state = _get_session(client, credential)
    assert state["stage"] == "blocked"
    assert state["current_activity_id"] == str(rows[1].activity_id)


def test_no_session_response_carries_another_activitys_output_or_content(
    client, participants, experiments, session, clock
):
    participant_id, credential = _enter(client, participants)
    rows = _seed(session, clock, participant_id, ["completed", "in_progress"])
    rows[0].partial_output = EARLIER_PARTIAL
    rows[1].partial_output = CURRENT_PARTIAL
    session.add(
        Submission(
            activity_progress_id=rows[0].id,
            participant_id=participant_id,
            activity_id=rows[0].activity_id,
            raw_output=EARLIER_OUTPUT,
            submitted_at=rows[0].ended_at,
            idempotency_key=new_id(),
            content_sha256=hashlib.sha256(EARLIER_OUTPUT.encode()).hexdigest(),
        )
    )
    session.flush()

    responses = [
        client.get(SESSION, headers={"Authorization": f"Bearer {credential}"}),
        client.post(ENTRY, json={"participant_code": CODE}),
    ]
    for response in responses:
        assert response.status_code == 200
        for sentinel in (EARLIER_OUTPUT, EARLIER_PARTIAL, CURRENT_PARTIAL):
            assert sentinel not in response.text
        assert str(rows[0].activity_id) not in response.text
    assert set(responses[0].json()) == SESSION_FIELDS
    assert set(responses[1].json()["session"]) == SESSION_FIELDS
    assert experiments.calls["get_task_variant_content"] == 0
