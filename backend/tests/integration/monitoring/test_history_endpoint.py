# ruff: noqa: F811  (imported pytest fixtures are re-declared as test arguments)
"""The conversation history load through HTTP over the real services on a committed PostgreSQL
database (Spec 05 task 7.1: IT-11, IT-12, IT-14, IT-15, IT-16)."""

import uuid
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

from app.core.clock import get_clock
from app.core.config import Settings, get_settings
from app.main import create_app
from app.modules.ai_interaction.errors import InteractionStoreError
from app.modules.ai_interaction.repository import InteractionRepository, TurnKey
from app.modules.ai_interaction.service import build_turn
from app.modules.monitoring import history_router
from app.modules.monitoring import router as monitoring_router
from app.modules.monitoring.assumptions import CURRENT, DRAFTED, FULL_HISTORY
from app.modules.monitoring.gateways import ProviderOp, Providers
from tests.integration.monitoring.test_detail_endpoint import (  # noqa: F401  (fixtures)
    _finish,
    plan,
    runtime,
)
from tests.integration.monitoring.test_overview_endpoint import (  # noqa: F401  (fixtures)
    client,
    counted,
)
from tests.integration.runtime.test_contract_real_providers import (  # noqa: F401  (fixtures)
    Definition,
    _assigned,
    committed_engine,
    db,
    definition,
    new_session,
    real_lock,
)

T0 = datetime(2026, 12, 1, 9, 0, tzinfo=UTC)
PROMPT = "  <b>שאלה</b> & <script>x</script>\r\n  שורה שנייה  \n"


def _history(experiment_id, participant_id) -> str:
    return (
        f"/api/v1/researcher/experiments/{experiment_id}/monitoring/"
        f"participants/{participant_id}/history"
    )


def _detail(experiment_id, participant_id) -> str:
    return (
        f"/api/v1/researcher/experiments/{experiment_id}/monitoring/participants/{participant_id}"
    )


def _record(new_session, participant_id, activity_id, *prompts, unanswered=False):
    session = new_session()
    repository = InteractionRepository(session)
    for index, prompt in enumerate(prompts):
        received = T0 + timedelta(minutes=index)
        turn = build_turn(2 * index + 1, prompt, f"reply {index}", received, received)
        repository.insert_turn(TurnKey(participant_id, activity_id, uuid.uuid4()), turn)
    session.commit()


@pytest.fixture
def full_app(committed_engine, clock, counted):
    factory = sessionmaker(bind=committed_engine, expire_on_commit=False)
    settings = Settings(release_scope="full")
    app = create_app(settings)
    app.dependency_overrides[get_settings] = lambda: settings
    app.dependency_overrides[monitoring_router.get_snapshot_session_factory] = lambda: factory
    app.dependency_overrides[monitoring_router.get_providers] = lambda: counted[0]
    app.dependency_overrides[get_clock] = lambda: clock
    return app


@pytest.fixture
def full_client(full_app):
    return TestClient(full_app, raise_server_exceptions=False)


def _use(app, **replaced: ProviderOp) -> None:
    providers = Providers(
        **{**app.dependency_overrides[monitoring_router.get_providers]().__dict__}
    )
    providers = Providers(**{**providers.__dict__, **replaced})
    app.dependency_overrides[monitoring_router.get_providers] = lambda: providers


def test_chat_on_a_started_occurrence_with_no_submission_is_shown_to_its_participant_only(
    full_client, runtime, plan, db, definition, new_session, counted
):
    mine, other = _assigned(db, definition), _assigned(db, definition)
    first = runtime.start_current(mine, None).activity_id
    runtime.start_current(other, None)
    _record(new_session, mine, first, PROMPT, "second")
    _record(new_session, other, first, "OTHER-PARTICIPANT-TEXT")
    _, calls = counted

    response = full_client.get(_history(definition.experiment_id, mine))

    assert response.status_code == 200 and response.headers["cache-control"] == "no-store"
    body = response.json()
    # L3 documented calls: roster, progress, submissions (ids only), plan and records once each.
    assert calls == {"roster": 1, "plan": 1, "progress": 1, "submissions": 1, "interactions": 1}
    assert [o["activity_id"] for o in body["occurrences"]] == [
        str(a.activity_id) for a in plan.activities
    ]
    started, not_started = body["occurrences"]
    assert started["message_class"] == "MC-21" and started["message_count"] == 4
    assert [m["sequence"] for m in started["messages"]] == [1, 2, 3, 4]
    assert [m["sender"] for m in started["messages"]][:2] == ["participant", "assistant"]
    assert started["messages"][0]["content"] == PROMPT  # exact text, no trimming or markup
    assert not_started["message_class"] == "MC-3" and not_started["messages"] == []
    assert body["integrity_warning"] is False and body["unmatched_messages"] == []
    assert "OTHER-PARTICIPANT-TEXT" not in response.text
    assert all(s["status"] == "current" for s in body["sources"] if s["source"] != "labels")


def test_history_is_found_only_for_a_roster_member(full_client, db, definition):
    other = db.experiment(paths=0).experiment_id
    stranger = db.participant(other)
    for pid in (uuid.uuid4(), stranger):
        response = full_client.get(_history(definition.experiment_id, pid))
        assert response.status_code == 404
        assert response.json() == {"detail": {"code": "participant_not_in_experiment"}}
    unknown = full_client.get(_history(uuid.uuid4(), uuid.uuid4()))
    assert unknown.json() == {"detail": {"code": "experiment_not_found"}}


def test_a_message_matching_no_occurrence_is_listed_as_metadata_only(
    full_client, runtime, db, definition, new_session
):
    pid = _assigned(db, definition)
    runtime.start_current(pid, None)
    _record(new_session, pid, uuid.uuid4(), "STRAY-PROMPT")
    response = full_client.get(_history(definition.experiment_id, pid))
    body = response.json()
    assert [u["sender"] for u in body["unmatched_messages"]] == ["participant", "assistant"]
    assert set(body["unmatched_messages"][0]) == {"sequence", "sender", "created_at"}
    assert "STRAY-PROMPT" not in response.text
    assert "MC-24" in {m["message_class"] for m in body["messages"]}


def test_repeated_deliveries_are_not_ambiguous_but_distinct_confirmations_withhold(
    full_client, full_app, runtime, plan, db, definition, clock, new_session, counted
):
    pid = _assigned(db, definition)
    _finish(runtime, plan, pid, clock, count=1)
    first = plan.activities[0].activity_id
    _record(new_session, pid, first, "kept")
    real = counted[0].list_submissions

    def repeated(*args):
        records = real.call(*args)
        return [*records, *records]

    def distinct(*args):
        records = real.call(*args)
        return [*records, records[0].model_copy(update={"submission_id": uuid.uuid4()})]

    _use(full_app, list_submissions=ProviderOp("submissions", repeated))
    ok = full_client.get(_history(definition.experiment_id, pid)).json()["occurrences"][0]
    assert ok["message_class"] == "MC-21" and ok["reason"] is None

    _use(full_app, list_submissions=ProviderOp("submissions", distinct))
    response = full_client.get(_history(definition.experiment_id, pid))
    withheld = response.json()["occurrences"][0]
    assert withheld["message_class"] == "MC-4" and withheld["reason"] == "ambiguous_confirmations"
    assert withheld["messages"] == [] and "kept" not in response.text
    assert "SECRET" not in response.text


def test_the_submission_output_never_reaches_the_history_response(
    full_client, runtime, plan, db, definition, clock
):
    pid = _assigned(db, definition)
    _finish(runtime, plan, pid, clock, count=1, output="CONFIRMED-ANSWER-TEXT")
    response = full_client.get(_history(definition.experiment_id, pid))
    assert response.status_code == 200 and "CONFIRMED-ANSWER-TEXT" not in response.text
    assert "raw_output" not in response.text


@pytest.mark.parametrize("profile", [CURRENT, DRAFTED], ids=["current", "drafted"])
def test_without_the_linkage_guarantees_every_message_is_withheld_and_never_read(
    full_client, full_app, runtime, db, definition, new_session, counted, profile
):
    pid = _assigned(db, definition)
    first = runtime.start_current(pid, None).activity_id
    _record(new_session, pid, first, "WITHHELD-TEXT")
    full_app.dependency_overrides[history_router.get_history_profile] = lambda: profile
    _, calls = counted

    response = full_client.get(_history(definition.experiment_id, pid))

    body = response.json()
    assert {o["message_class"] for o in body["occurrences"]} == {"MC-4"}
    assert {o["reason"] for o in body["occurrences"]} == {"guarantees_absent"}
    assert body["integrity_warning"] is True and "WITHHELD-TEXT" not in response.text
    assert "interactions" not in calls and "submissions" not in calls


def test_the_full_profile_reads_the_records(full_client, full_app, runtime, db, definition):
    pid = _assigned(db, definition)
    runtime.start_current(pid, None)
    full_app.dependency_overrides[history_router.get_history_profile] = lambda: FULL_HISTORY
    assert full_client.get(_history(definition.experiment_id, pid)).status_code == 200


def test_a_failed_history_read_is_a_failed_history_while_the_detail_succeeds(
    full_client, full_app, runtime, db, definition, new_session
):
    pid = _assigned(db, definition)
    first = runtime.start_current(pid, None).activity_id
    _record(new_session, pid, first, "hidden by the failure")

    def broken(*_args):
        raise InteractionStoreError

    _use(
        full_app,
        list_interactions=ProviderOp("interactions", broken, technical=(InteractionStoreError,)),
    )

    history = full_client.get(_history(definition.experiment_id, pid))
    detail = full_client.get(_detail(definition.experiment_id, pid))

    assert history.status_code == 200
    body = history.json()
    assert {(o["message_class"], o["read_status"]) for o in body["occurrences"]} == {
        ("MC-2", "failed")
    }
    assert all(o["messages"] == [] and o["message_count"] is None for o in body["occurrences"])
    assert {s["source"]: s["status"] for s in body["sources"]}["interactions"] == "unavailable"
    assert "hidden by the failure" not in history.text
    assert detail.status_code == 200 and detail.json()["participant"]["state"]["value"]


def test_minimum_v1_has_no_history_route_and_makes_no_records_call(
    client, runtime, db, definition, new_session, counted
):
    pid = _assigned(db, definition)
    first = runtime.start_current(pid, None).activity_id
    _record(new_session, pid, first, "MINIMUM-TEXT")
    _, calls = counted

    response = client.get(_history(definition.experiment_id, pid))

    assert response.status_code == 404
    assert "MINIMUM-TEXT" not in response.text and "interactions" not in calls
    # The detail still works and carries no message.
    detail = client.get(_detail(definition.experiment_id, pid))
    assert detail.status_code == 200 and "MINIMUM-TEXT" not in detail.text
    assert "interactions" not in calls
