"""History of the current activity on PostgreSQL (Spec 04, task 4.1; design History retrieval and
refusal, I-2).

Empty, ordered, scoped to the identified participant and the requested activity, a substituted
activity id, another participant, a failed read, and no write. The application is composed by the
real `main.py` with contract-conforming fakes of `participants` and `runtime`.
"""

import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError

from app.core.ids import EntityId
from app.modules.ai_interaction.repository import InteractionRepository
from app.modules.ai_interaction.router import get_chat_service
from app.modules.ai_interaction.service import ChatService
from tests.fakes.ai_interaction import Context, FakeIdentity, FakeSource, NotAssigned, full_app
from tests.integration.ai_interaction.conftest import URL, stored_rows

FIELDS = {"interaction_id", "sequence", "sender", "content", "created_at"}
REFUSED = {"detail": {"code": "chat_unavailable"}}


class ActiveActivities:
    """A fake `get_activity_context`: allowed and active only for the occurrences in `active`,
    NotAssigned for any other, as Runtime answers for an activity not assigned to the caller."""

    def __init__(self) -> None:
        self.active: set[tuple[EntityId, EntityId]] = set()
        self.calls: list[tuple[EntityId, EntityId]] = []

    def __call__(self, db, participant_id: EntityId, activity_id: EntityId):
        self.calls.append((participant_id, activity_id))
        if (participant_id, activity_id) not in self.active:
            raise NotAssigned()
        return Context(ai_access_allowed=True, activity_active=True)


class Study:
    def __init__(self, session, clock) -> None:
        self.identity = FakeIdentity()
        self.runtime = ActiveActivities()
        self.source = FakeSource()
        self.app = full_app(
            self.identity, self.runtime, session=session, clock=clock, source=self.source
        )
        self.client = TestClient(self.app)

    def participant(self, credential: str) -> EntityId:
        return self.identity.issue(credential)

    def activate(self, participant_id: EntityId) -> EntityId:
        activity_id = uuid.uuid4()
        self.runtime.active.add((participant_id, activity_id))
        return activity_id

    def end(self, participant_id: EntityId, activity_id: EntityId) -> None:
        self.runtime.active.discard((participant_id, activity_id))

    def send(self, credential: str, activity_id: EntityId, content: str):
        body = {"request_key": str(uuid.uuid4()), "content": content}
        response = self.client.post(URL.format(activity_id), json=body, headers=_auth(credential))
        assert response.status_code == 200
        return response.json()

    def history(self, credential: str, activity_id: EntityId):
        return self.client.get(URL.format(activity_id), headers=_auth(credential))


def _auth(credential: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {credential}"}


@pytest.fixture
def study(chat_session, clock) -> Study:
    return Study(chat_session, clock)


def _contents(response) -> list[str]:
    return [m["content"] for m in response.json()["messages"]]


def test_an_activity_without_messages_returns_an_empty_list(study, migrated_connection):
    alice = study.participant("alice")
    activity = study.activate(alice)

    response = study.history("alice", activity)

    assert response.status_code == 200
    assert response.json() == {"messages": []}
    assert stored_rows(migrated_connection) == []


def test_the_history_is_ordered_by_sequence_and_matches_the_stored_rows(study, migrated_connection):
    alice = study.participant("alice")
    activity = study.activate(alice)
    first = study.send("alice", activity, "׳©׳׳׳” ׳¨׳׳©׳•׳ ׳”")
    second = study.send("alice", activity, "׳©׳׳׳” ׳©׳ ׳™׳™׳”")

    response = study.history("alice", activity)

    assert response.status_code == 200
    messages = response.json()["messages"]
    rows = stored_rows(migrated_connection)
    assert [m["sequence"] for m in messages] == [1, 2, 3, 4]
    assert [m["sender"] for m in messages] == ["participant", "assistant"] * 2
    assert messages == [
        first["participant_message"],
        first["assistant_message"],
        second["participant_message"],
        second["assistant_message"],
    ]
    for message, row in zip(messages, rows, strict=True):
        assert set(message) == FIELDS
        assert message["interaction_id"] == str(row["interaction_id"])
        assert message["content"] == row["content"]
    assert str(alice) not in response.text
    for row in rows:
        assert str(row["request_key"]) not in response.text


def test_the_history_is_scoped_to_the_participant_and_the_activity(study, migrated_connection):
    alice, bob = study.participant("alice"), study.participant("bob")
    earlier = study.activate(alice)
    study.send("alice", earlier, "alice earlier")
    study.end(alice, earlier)
    current = study.activate(alice)
    bobs = study.activate(bob)
    study.send("bob", bobs, "bob current")

    # A new activity shows no earlier messages, and none of another participant.
    assert _contents(study.history("alice", current)) == []
    study.send("alice", current, "alice current")
    assert _contents(study.history("alice", current)) == ["alice current", study.source.reply]
    assert _contents(study.history("bob", bobs)) == ["bob current", study.source.reply]


@pytest.mark.parametrize("substitute", ["own_ended_activity", "other_participants_activity"])
def test_a_substituted_activity_id_returns_nothing(study, migrated_connection, substitute):
    alice, bob = study.participant("alice"), study.participant("bob")
    earlier = study.activate(alice)
    study.send("alice", earlier, "alice earlier")
    study.end(alice, earlier)
    current = study.activate(alice)
    bobs = study.activate(bob)
    study.send("bob", bobs, "bob current")
    rows = stored_rows(migrated_connection)
    named = earlier if substitute == "own_ended_activity" else bobs

    response = study.history("alice", named)

    assert response.status_code == 403
    assert response.json() == REFUSED
    for row in rows:
        assert row["content"] not in response.text
    # The authorized activity is unaffected.
    assert _contents(study.history("alice", current)) == []
    assert stored_rows(migrated_connection) == rows


def test_another_participant_sharing_an_activity_id_sees_only_their_own(study, migrated_connection):
    """Even if Runtime authorized two participants for one activity id, each query is keyed by
    the identified participant."""
    alice, bob = study.participant("alice"), study.participant("bob")
    shared = study.activate(alice)
    study.runtime.active.add((bob, shared))
    study.send("alice", shared, "alice message")

    assert _contents(study.history("bob", shared)) == []
    study.send("bob", shared, "bob message")
    assert _contents(study.history("bob", shared)) == ["bob message", study.source.reply]
    assert _contents(study.history("alice", shared)) == ["alice message", study.source.reply]


def test_reading_the_history_writes_nothing_and_calls_no_source(study, migrated_connection):
    alice = study.participant("alice")
    activity = study.activate(alice)
    study.send("alice", activity, "׳©׳׳׳”")
    rows = stored_rows(migrated_connection)
    calls = len(study.source.calls)

    for _ in range(3):
        assert study.history("alice", activity).status_code == 200

    assert stored_rows(migrated_connection) == rows
    assert len(study.source.calls) == calls


def test_the_source_receives_no_message_from_another_conversation(study):
    alice, bob = study.participant("alice"), study.participant("bob")
    first = study.activate(alice)
    study.send("alice", first, "alice first activity")
    study.end(alice, first)
    second = study.activate(alice)
    bobs = study.activate(bob)
    study.send("bob", bobs, "bob activity")
    study.send("alice", second, "alice second activity")

    assert [vars(call) for call in study.source.calls] == [
        {"content": "alice first activity"},
        {"content": "bob activity"},
        {"content": "alice second activity"},
    ]


class _ReadFails(InteractionRepository):
    def list_conversation(self, participant_id, activity_id):
        raise OperationalError("SELECT", {}, Exception("synthetic"))


def test_a_failed_read_is_a_technical_failure_and_never_an_empty_list(
    study, chat_session, clock, migrated_connection
):
    alice = study.participant("alice")
    activity = study.activate(alice)
    study.send("alice", activity, "׳©׳׳׳”")
    rows = stored_rows(migrated_connection)
    study.app.dependency_overrides[get_chat_service] = lambda: ChatService(
        chat_session, clock, study.source, 3000, repository=_ReadFails(chat_session)
    )

    response = study.history("alice", activity)

    assert response.status_code == 503
    assert response.json() == {"detail": {"code": "technical_failure"}}
    assert "messages" not in response.text
    assert stored_rows(migrated_connection) == rows
