"""`POST /activities/current/start` and the condition data in the payload (Spec 03, tasks 3.2 and
3.3; Requirements 2.2 to 2.4, 2.7, 2.10, 2.11, 3.1, 3.5, 3.7, 3.9, 3.18 to 3.21, 4.1, 4.2, 4.8,
5.1 to 5.5, 7.8)."""

import threading
import uuid
from datetime import UTC, datetime, timedelta

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, func, select, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from app.core.ids import EntityId, new_id
from app.main import app
from app.modules.runtime.gateways import (
    DefinitionRefNotFound,
    ExecutionPath,
    NoAssignment,
    ParticipantNotFound,
    PathActivity,
    TaskContent,
    TaskVariantContent,
    TaskVariantNotFound,
)
from app.modules.runtime.models import ActivityProgress, Participation
from app.modules.runtime.router import get_release_scope
from app.modules.runtime.service import RuntimeService
from tests.fakes.experiments import FakeExperiments
from tests.fakes.participants import FakeParticipants

ENTRY = "/api/v1/runtime/entry"
START = "/api/v1/runtime/activities/current/start"
CODE = "SYN-001"


class StoredContentInvalid(Exception):
    """Same name as the Spec 01 error that the contract does not list."""


class Flow:
    """A participant assigned to a path of `len(ai_flags)` activities with plain-text content."""

    def __init__(self, participants: FakeParticipants, experiments: FakeExperiments, ai_flags):
        self.participants = participants
        self.experiments = experiments
        self.participant_id = participants.add_participant(CODE)
        self.experiment_id = new_id()
        self.path_id, self.ref = new_id(), new_id()
        self.activities = tuple(
            PathActivity(
                activity_id=new_id(),
                position=i + 1,
                task_id=new_id(),
                task_variant_id=new_id(),
                condition_id=new_id(),
                ai_access_allowed=flag,
            )
            for i, flag in enumerate(ai_flags)
        )
        experiments.add_path(
            self.path_id,
            self.ref,
            ExecutionPath(experiment_id=self.experiment_id, activities=self.activities),
        )
        for a in self.activities:
            experiments.add_content(
                a.task_variant_id, self.ref, plain_content(f"text {a.position}")
            )
        participants.assign(self.participant_id, self.experiment_id, self.path_id, self.ref)
        self.credential = ""

    def id(self, position: int) -> EntityId:
        return self.activities[position - 1].activity_id


def plain_content(text_value: str, task_type="plain_text", schema_version=1, **extra):
    return TaskVariantContent(
        instructions=f"instructions {text_value}",
        scenario=f"scenario {text_value}",
        content=TaskContent(
            task_type=task_type, schema_version=schema_version, text=text_value, **extra
        ),
    )


@pytest.fixture
def flow(client, participants, experiments) -> Flow:
    f = Flow(participants, experiments, (False, True, False))
    response = client.post(ENTRY, json={"participant_code": CODE})
    f.credential = response.json()["credential"]
    return f


def _start(client, flow: Flow, expected: EntityId | None = None, **body):
    if expected is not None:
        body["expected_activity_id"] = str(expected)
    return client.post(START, json=body, headers={"Authorization": f"Bearer {flow.credential}"})


def _rows(db: Session) -> list[ActivityProgress]:
    db.expire_all()
    return list(db.scalars(select(ActivityProgress).order_by(ActivityProgress.position)))


def _states(db: Session) -> list[str]:
    return [r.state for r in _rows(db)]


def _complete(db: Session, clock, position: int) -> None:
    """Stand-in for a committed submission, which a later batch implements."""
    row = _rows(db)[position - 1]
    row.state = "completed"
    row.ended_at = clock.now()
    row.duration_ms = 1
    db.commit()


def test_first_start_returns_content_and_records_start_after_it(client, session, flow, clock):
    response = _start(client, flow)
    assert response.status_code == 200
    body = response.json()
    assert body["activity_id"] == str(flow.id(1))
    assert (body["position"], body["total"]) == (1, 3)
    assert body["instructions"] == "instructions text 1"
    assert body["content"] == {"task_type": "plain_text", "schema_version": 1, "text": "text 1"}
    assert _states(session) == ["in_progress", "not_started", "not_started"]
    assert _rows(session)[0].started_at == clock.now()


def test_refresh_retry_and_double_start_never_reset_started_at(client, session, flow, clock):
    first = _start(client, flow)
    started_at = _rows(session)[0].started_at
    clock.set(clock.now() + timedelta(minutes=3))
    for expected in (None, flow.id(1)):
        again = _start(client, flow, expected)
        assert again.status_code == 200
        assert again.json() == first.json()
    assert _rows(session)[0].started_at == started_at
    assert flow.participants.calls["lock_assignment"] == 1


def test_no_skipping_and_no_navigation_while_in_progress(client, session, flow):
    _start(client, flow)
    for target in (2, 3):
        response = _start(client, flow, flow.id(target))
        assert response.status_code == 409
        detail = response.json()["detail"]
        assert detail["code"] == "activity_changed"
        assert detail["session"]["current_activity_id"] == str(flow.id(1))
        assert "content" not in detail
    assert _states(session) == ["in_progress", "not_started", "not_started"]


def test_unknown_reference_is_not_on_the_path(client, session, flow):
    _start(client, flow)
    response = _start(client, flow, new_id())
    assert response.status_code == 403
    assert response.json()["detail"] == {"code": "activity_not_on_path"}
    assert _states(session) == ["in_progress", "not_started", "not_started"]


def test_reference_before_the_first_start_is_activity_changed(client, session, flow):
    response = _start(client, flow, flow.id(1))
    assert response.status_code == 409
    assert response.json()["detail"]["session"]["stage"] == "ready_to_start"
    assert flow.participants.calls["lock_assignment"] == 0


def test_delayed_request_for_a_completed_activity_starts_nothing(client, session, flow, clock):
    _start(client, flow)
    _complete(session, clock, 1)
    response = _start(client, flow, flow.id(1))
    assert response.status_code == 409
    assert response.json()["detail"]["session"]["current_activity_id"] == str(flow.id(2))
    assert _states(session) == ["completed", "not_started", "not_started"]
    # Without a reference only the first activity is accepted.
    assert _start(client, flow).status_code == 409
    assert _states(session) == ["completed", "not_started", "not_started"]
    ok = _start(client, flow, flow.id(2))
    assert ok.status_code == 200 and ok.json()["position"] == 2
    assert _states(session) == ["completed", "in_progress", "not_started"]


def test_stopped_path_and_finished_session_are_not_startable(client, session, flow, clock):
    _start(client, flow)
    row = _rows(session)[0]
    row.state = "timed_out"
    session.commit()
    response = _start(client, flow, flow.id(1))
    assert response.status_code == 409
    assert response.json()["detail"]["session"]["stage"] == "blocked"
    assert _states(session) == ["timed_out", "not_started", "not_started"]


@pytest.mark.parametrize(
    "failure",
    [TaskVariantNotFound(), DefinitionRefNotFound(), RuntimeError("x"), StoredContentInvalid()],
)
def test_content_failure_starts_nothing_and_retry_starts_normally(
    client, session, flow, experiments, failure
):
    experiments.raise_on["get_task_variant_content"] = failure
    response = _start(client, flow)
    assert response.status_code == 503
    assert response.json()["detail"] == {"code": "content_unavailable"}
    assert _states(session) == ["not_started"] * 3
    assert all(r.started_at is None for r in _rows(session))
    del experiments.raise_on["get_task_variant_content"]
    assert _start(client, flow).status_code == 200
    assert _states(session) == ["in_progress", "not_started", "not_started"]


def test_participant_not_found_at_the_lock_is_session_unavailable(
    client, session, flow, participants
):
    secret = f"participant {flow.participant_id} missing in participants table"
    participants.raise_on["lock_assignment"] = ParticipantNotFound(secret)
    response = _start(client, flow)
    assert response.status_code == 503
    assert response.json() == {"detail": {"code": "session_unavailable"}}
    assert secret not in response.text
    assert "ParticipantNotFound" not in response.text
    assert str(flow.participant_id) not in response.text
    assert _rows(session) == []
    assert session.scalar(select(func.count()).select_from(Participation)) == 0


def test_no_assignment_at_the_lock_stays_no_path_assigned(client, session, flow, participants):
    participants.raise_on["lock_assignment"] = NoAssignment()
    response = _start(client, flow)
    assert response.status_code == 409
    assert response.json() == {"detail": {"code": "no_path_assigned"}}
    assert _rows(session) == []
    assert session.scalar(select(func.count()).select_from(Participation)) == 0


@pytest.mark.parametrize(
    ("task_type", "version"),
    [("unknown_type", 1), ("plain_text", 2), ("mobile_plan", 9)],
)
def test_unsupported_content_is_a_content_failure(
    client, session, flow, experiments, task_type, version
):
    experiments.add_content(
        flow.activities[0].task_variant_id, flow.ref, plain_content("x", task_type, version)
    )
    response = _start(client, flow)
    assert response.status_code == 503
    assert response.json()["detail"] == {"code": "content_unavailable"}
    assert _states(session) == ["not_started"] * 3


@pytest.mark.parametrize("position", [1, 2])
def test_mobile_plan_content_passes_through_unchanged(client, session, flow, experiments, position):
    # Position 2 has AI access and position 1 does not: the content is the same either way.
    offers = [{"plan_name": "B", "advertised_price": "49.90"}, {"plan_name": "A", "tabs": {}}]
    activity = flow.activities[position - 1]
    experiments.add_content(
        activity.task_variant_id, flow.ref, plain_content("x", "mobile_plan", 1, offers=offers)
    )
    if position == 2:
        _start(client, flow)
        client.post(
            f"/api/v1/runtime/activities/{flow.id(1)}/submission",
            json={"raw_output": "answer"},
            headers={
                "Authorization": f"Bearer {flow.credential}",
                "Idempotency-Key": str(uuid.uuid4()),
            },
        )
    response = _start(client, flow, flow.id(2) if position == 2 else None)
    assert response.status_code == 200
    assert response.json()["content"] == {
        "task_type": "mobile_plan",
        "schema_version": 1,
        "text": "x",
        "offers": offers,
    }
    assert _states(session)[position - 1] == "in_progress"


def test_resume_failure_keeps_state_and_original_started_at(
    client, session, flow, experiments, clock
):
    _start(client, flow)
    started_at = _rows(session)[0].started_at
    clock.set(clock.now() + timedelta(minutes=5))
    experiments.raise_on["get_task_variant_content"] = RuntimeError()
    assert _start(client, flow).status_code == 503
    assert _states(session) == ["in_progress", "not_started", "not_started"]
    assert _rows(session)[0].started_at == started_at
    del experiments.raise_on["get_task_variant_content"]
    assert _start(client, flow).status_code == 200
    assert _rows(session)[0].started_at == started_at


def test_plain_text_content_passes_through_unchanged(client, flow):
    first = _start(client, flow).json()["content"]
    assert first == {"task_type": "plain_text", "schema_version": 1, "text": "text 1"}


def test_at_most_one_activity_is_in_progress_after_every_step(client, session, flow, clock):
    steps = [None, flow.id(1), flow.id(2), flow.id(3), None]
    for expected in steps:
        _start(client, flow, expected)
        assert _states(session).count("in_progress") <= 1
    _complete(session, clock, 1)
    for expected in (flow.id(1), flow.id(3), None, flow.id(2), flow.id(2)):
        _start(client, flow, expected)
        assert _states(session).count("in_progress") <= 1
    assert _states(session) == ["completed", "in_progress", "not_started"]


# Task 3.3: condition data by release scope.


def _scope(value: str) -> None:
    app.dependency_overrides[get_release_scope] = lambda: value


def test_minimum_scope_omits_ai_field_and_has_no_chat_route(client, session, flow):
    _scope("minimum")
    body = _start(client, flow).json()
    assert "ai_access_allowed" not in body
    assert not [r for r in app.routes if "chat" in getattr(r, "path", "").lower()]


def test_full_scope_follows_the_stored_row_for_both_values(client, session, flow, clock):
    _scope("full")
    assert _start(client, flow).json()["ai_access_allowed"] is False
    _complete(session, clock, 1)
    assert _start(client, flow, flow.id(2)).json()["ai_access_allowed"] is True


def test_changed_latest_definition_and_request_never_change_the_condition(
    client, session, flow, experiments
):
    _scope("full")
    flipped = tuple(a.model_copy(update={"ai_access_allowed": True}) for a in flow.activities)
    experiments.add_path(
        flow.path_id, new_id(), ExecutionPath(experiment_id=flow.experiment_id, activities=flipped)
    )
    assert _start(client, flow).json()["ai_access_allowed"] is False
    forged = _start(client, flow, ai_access_allowed=True)
    assert forged.status_code == 422
    assert [r.ai_access_allowed for r in _rows(session)] == [False, True, False]


# Concurrency, with separate connections on a scratch database.


class _ScratchDb:
    def __init__(self, test_database_url: str) -> None:
        parsed = make_url(test_database_url)
        self.name = f"{parsed.database}_start_{uuid.uuid4().hex[:8]}"
        self.admin = create_engine(parsed.set(database="postgres"), isolation_level="AUTOCOMMIT")
        with self.admin.connect() as c:
            c.execute(text(f'CREATE DATABASE "{self.name}"'))
        self.engine = create_engine(parsed.set(database=self.name))
        cfg = Config("alembic.ini")
        with self.engine.begin() as conn:
            cfg.attributes["connection"] = conn
            command.upgrade(cfg, "head")

    def close(self) -> None:
        self.engine.dispose()
        with self.admin.connect() as c:
            c.execute(text(f'DROP DATABASE IF EXISTS "{self.name}" WITH (FORCE)'))
        self.admin.dispose()


def _parallel_starts(test_database_url, clock, participants, experiments, expectations):
    scratch = _ScratchDb(test_database_url)
    try:
        fixture = Flow(participants, experiments, (False, True))
        barrier = threading.Barrier(len(expectations(fixture)))
        outcomes: list[tuple[str, object]] = []

        def worker(expected: EntityId | None) -> None:
            with Session(scratch.engine) as db:
                service = RuntimeService(db, clock, participants, experiments)
                barrier.wait()
                try:
                    outcomes.append(("ok", service.start_current(fixture.participant_id, expected)))
                except Exception as exc:  # noqa: BLE001 - classified by the assertions
                    outcomes.append((type(exc).__name__, exc))

        threads = [threading.Thread(target=worker, args=(e,)) for e in expectations(fixture)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        with Session(scratch.engine) as db:
            rows = list(db.scalars(select(ActivityProgress).order_by(ActivityProgress.position)))
            in_progress = db.scalar(
                select(func.count()).where(ActivityProgress.state == "in_progress")
            )
        return outcomes, rows, in_progress
    finally:
        scratch.close()


def test_parallel_starts_give_one_start_and_one_resume(
    test_database_url, clock, participants, experiments
):
    clock.set(datetime(2026, 1, 1, tzinfo=UTC))
    outcomes, rows, in_progress = _parallel_starts(
        test_database_url, clock, participants, experiments, lambda f: [None] * 6
    )
    assert [kind for kind, _ in outcomes] == ["ok"] * 6
    assert len({o.activity_id for _, o in outcomes}) == 1
    assert in_progress == 1
    assert rows[0].started_at == clock.now()
    assert participants.calls["lock_assignment"] >= 1


def test_parallel_starts_for_different_activities_start_at_most_one(
    test_database_url, clock, participants, experiments
):
    outcomes, rows, in_progress = _parallel_starts(
        test_database_url,
        clock,
        participants,
        experiments,
        lambda f: [None, f.id(2), None, f.id(2)],
    )
    assert in_progress == 1
    assert [r.state for r in rows] == ["in_progress", "not_started"]
    assert sorted(kind for kind, _ in outcomes) == [
        "ActivityChanged",
        "ActivityChanged",
        "ok",
        "ok",
    ]
