"""The chat turn end to end on PostgreSQL (Spec 04 tasks 3.2 to 3.4; design Chat turn, Retries).

I-1 successful turn and receipt-time semantics, I-4 technical failures, I-5 replay, I-8 retries
after an uncertain commit, and the validation rule that a rejected request calls no source and
writes nothing. The application is composed by the real `main.py` with contract-conforming fakes
of `participants` and `runtime`.
"""

import logging
import uuid
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app.modules.ai_interaction.errors import TECHNICAL_FAILURE_EVENT
from app.modules.ai_interaction.mock_scenarios import DEFAULT_REPLY, REDIRECT_RESPONSE, SCENARIOS
from app.modules.ai_interaction.repository import InteractionRepository
from app.modules.ai_interaction.router import get_chat_service
from app.modules.ai_interaction.schemas import MAX_CONTENT_LENGTH
from app.modules.ai_interaction.service import ChatService
from tests.fakes.ai_interaction import FakeActivityContext, FakeIdentity, FakeSource, full_app
from tests.integration.ai_interaction.conftest import CREDENTIAL, HEADERS, URL, stored_rows

TECHNICAL = {"detail": {"code": "technical_failure"}}
STEP = timedelta(milliseconds=750)
QUESTION = "  איך משווים בין שתי חבילות גלישה?\nומה חשוב לבדוק?\n"


class Chat:
    def __init__(self, session, clock, source: FakeSource | None = None) -> None:
        self.clock = clock
        self.identity = FakeIdentity()
        self.participant_id = self.identity.issue(CREDENTIAL)
        self.context = FakeActivityContext()
        self.source = source
        # Runs between the receipt-time capture and the identification result.
        self.during_identification = lambda: None
        self.app = full_app(
            self._identify, self.context, session=session, clock=clock, source=source
        )
        self.client = TestClient(self.app)
        self.activity_id = uuid.uuid4()

    def _identify(self, credential: str):
        self.during_identification()
        return self.identity(credential)

    def send(self, content: str = QUESTION, key: uuid.UUID | None = None):
        body = {"request_key": str(key or uuid.uuid4()), "content": content}
        return self.client.post(URL.format(self.activity_id), json=body, headers=HEADERS)


@pytest.fixture
def source() -> FakeSource:
    return FakeSource()


@pytest.fixture
def chat(chat_session, clock, source) -> Chat:
    return Chat(chat_session, clock, source)


def _failure_lines(caplog) -> list[str]:
    return [r.getMessage() for r in caplog.records if TECHNICAL_FAILURE_EVENT in r.getMessage()]


def test_a_successful_turn_stores_exactly_what_it_returns(chat, source, migrated_connection):
    """I-1, AP-6, AP-12."""
    received_at = chat.clock.now()

    def advance() -> None:
        chat.clock.set(chat.clock.now() + STEP)

    # Identification and generation take time; neither moves the participant's receipt time.
    chat.during_identification = advance
    source.gate = advance
    key = uuid.uuid4()

    response = chat.send(QUESTION, key)

    assert response.status_code == 200
    body = response.json()
    rows = stored_rows(migrated_connection)
    assert [(r["sequence"], r["sender"]) for r in rows] == [(1, "participant"), (2, "assistant")]
    assert [r["content"] for r in rows] == [QUESTION, source.reply]
    assert {r["request_key"] for r in rows} == {key}
    assert {(r["participant_id"], r["activity_id"]) for r in rows} == {
        (chat.participant_id, chat.activity_id)
    }
    assert rows[0]["created_at"] == received_at
    assert rows[1]["created_at"] == received_at + 2 * STEP
    for view, row in zip(
        (body["participant_message"], body["assistant_message"]), rows, strict=True
    ):
        assert set(view) == {"interaction_id", "sequence", "sender", "content", "created_at"}
        assert view["interaction_id"] == str(row["interaction_id"])
        assert view["sequence"] == row["sequence"]
        assert view["sender"] == row["sender"]
        assert view["content"] == row["content"]
    assert str(key) not in response.text
    assert str(chat.participant_id) not in response.text
    assert source.calls[0].content == QUESTION


def test_a_new_turn_is_appended_after_the_existing_messages(chat, migrated_connection):
    first = chat.send("שאלה ראשונה")
    second = chat.send("שאלה שנייה")
    assert [first.status_code, second.status_code] == [200, 200]
    assert second.json()["participant_message"]["sequence"] == 3
    assert second.json()["assistant_message"]["sequence"] == 4
    assert [r["sequence"] for r in stored_rows(migrated_connection)] == [1, 2, 3, 4]


def test_the_source_receives_only_the_current_message_text(chat, source):
    chat.send("שאלה ראשונה")
    chat.send("שאלה שנייה")
    assert [call.content for call in source.calls] == ["שאלה ראשונה", "שאלה שנייה"]


@pytest.mark.parametrize("source", [None], ids=["scripted"])
def test_redirect_and_unmatched_replies_are_ordinary_persisted_turns(chat, migrated_connection):
    """4.6 to 4.9, 5.6: the real scripted source; the participant keeps chatting."""
    unrelated = chat.send("מה מזג האוויר בפריז מחר?")
    unmatched = chat.send("שלום")
    related = chat.send("כמה עולה חבילה של 20 גיגה?")
    assert [r.status_code for r in (unrelated, unmatched, related)] == [200, 200, 200]
    assert unrelated.json()["assistant_message"]["content"] == REDIRECT_RESPONSE
    assert unmatched.json()["assistant_message"]["content"] == DEFAULT_REPLY
    plans = next(s for s in SCENARIOS if s.name == "plans_compare")
    assert related.json()["assistant_message"]["content"] == plans.reply
    rows = stored_rows(migrated_connection)
    assert [r["sequence"] for r in rows] == [1, 2, 3, 4, 5, 6]
    assert [r["content"] for r in rows if r["sender"] == "assistant"] == [
        REDIRECT_RESPONSE,
        DEFAULT_REPLY,
        plans.reply,
    ]


@pytest.mark.parametrize(
    "body",
    [
        {"request_key": str(uuid.uuid4()), "content": " \u00a0\n\u3000"},
        {"request_key": str(uuid.uuid4()), "content": "א" * (MAX_CONTENT_LENGTH + 1)},
        {"request_key": "not-a-key", "content": "שאלה"},
        {"content": "שאלה"},
    ],
    ids=["blank", "too-long", "malformed-key", "missing-key"],
)
def test_a_rejected_request_calls_no_source_and_writes_nothing(
    chat, source, migrated_connection, body
):
    """5.4."""
    response = chat.client.post(URL.format(chat.activity_id), json=body, headers=HEADERS)
    assert response.status_code == 422
    assert source.calls == []
    assert stored_rows(migrated_connection) == []


def test_content_at_the_limit_is_stored_unchanged(chat, migrated_connection):
    content = "\nא" * (MAX_CONTENT_LENGTH // 2)
    assert chat.send(content).status_code == 200
    assert stored_rows(migrated_connection)[0]["content"] == content


# I-4: a failed turn leaves nothing and writes one log entry.


class _SecondInsertFails(InteractionRepository):
    def _insert(self, record):
        if record.sender == "assistant":
            raise OperationalError("INSERT", {}, Exception("synthetic"))
        super()._insert(record)


def _use_repository(chat: Chat, session, repository_class) -> None:
    chat.app.dependency_overrides[get_chat_service] = lambda: ChatService(
        session, chat.clock, chat.source, 3000, repository=repository_class(session)
    )


@pytest.mark.parametrize("failure", ["gateway", "source", "second_insert", "empty_reply"])
def test_a_technical_failure_leaves_no_row_and_one_log_entry(
    chat, source, chat_session, migrated_connection, caplog, failure
):
    caplog.set_level(logging.INFO)
    expected_reason = {
        "gateway": "context_failed",
        "source": "generation_failed",
        "second_insert": "persist_failed",
        "empty_reply": "persist_failed",
    }[failure]
    if failure == "gateway":
        chat.context.error = ConnectionError("synthetic outage")
    elif failure == "source":
        source.error = RuntimeError("synthetic")
    elif failure == "second_insert":
        _use_repository(chat, chat_session, _SecondInsertFails)
    else:
        # The database's content check rejects the second row: a real failure of the insert.
        source.reply = ""

    response = chat.send()

    assert response.status_code == 503
    assert response.json() == TECHNICAL
    assert stored_rows(migrated_connection) == []
    lines = _failure_lines(caplog)
    assert len(lines) == 1
    assert f"reason={expected_reason}" in lines[0]
    assert QUESTION.strip() not in lines[0]
    assert "saved" not in response.text
    # The conversation still works after the failure.
    source.error, source.reply = None, "תשובה"
    _use_repository(chat, chat_session, InteractionRepository)
    chat.context.error = None
    assert chat.send().status_code == 200
    assert [r["sequence"] for r in stored_rows(migrated_connection)] == [1, 2]


# I-5: replay.


def test_a_replay_returns_the_stored_turn_with_no_source_call_and_no_write(
    chat, source, migrated_connection
):
    key = uuid.uuid4()
    original = chat.send(QUESTION, key)
    rows = stored_rows(migrated_connection)
    chat.clock.set(chat.clock.now() + timedelta(minutes=5))
    source.reply = "a reply that must never be stored"

    replay = chat.send(QUESTION, key)

    assert replay.status_code == 200
    assert replay.json() == original.json()
    assert len(source.calls) == 1
    assert stored_rows(migrated_connection) == rows
    # The replay was authorized like any request (9.2, AP-2).
    assert len(chat.context.calls) == 2


def test_the_same_key_with_other_text_is_a_conflict_and_writes_nothing(
    chat, source, migrated_connection
):
    key = uuid.uuid4()
    chat.send(QUESTION, key)
    rows = stored_rows(migrated_connection)

    conflict = chat.send(QUESTION.strip(), key)

    assert conflict.status_code == 409
    assert conflict.json() == {"detail": {"code": "request_key_reuse"}}
    assert len(source.calls) == 1
    assert stored_rows(migrated_connection) == rows


def test_the_same_text_under_a_new_key_is_a_new_turn(chat, source, migrated_connection):
    first = chat.send(QUESTION)
    second = chat.send(QUESTION)
    assert second.status_code == 200
    assert (
        second.json()["participant_message"]["interaction_id"]
        != (first.json()["participant_message"]["interaction_id"])
    )
    assert [r["sequence"] for r in stored_rows(migrated_connection)] == [1, 2, 3, 4]
    assert len(source.calls) == 2


@pytest.mark.parametrize("ended", ["inactive", "access_withdrawn"])
def test_a_replay_after_the_activity_ended_is_a_refusal_with_no_content(
    chat, source, migrated_connection, ended
):
    """I-5, 9.2 to 9.4: authorization is repeated before anything stored is returned."""
    key = uuid.uuid4()
    chat.send(QUESTION, key)
    rows = stored_rows(migrated_connection)
    if ended == "inactive":
        chat.context.set(ai_access_allowed=True, activity_active=False)
    else:
        chat.context.set(ai_access_allowed=False, activity_active=True)

    retry = chat.send(QUESTION, key)

    assert retry.status_code == 403
    assert retry.json() == {"detail": {"code": "chat_unavailable"}}
    assert source.reply not in retry.text
    assert len(source.calls) == 1
    assert stored_rows(migrated_connection) == rows


def test_a_retry_that_fails_identification_returns_nothing(chat, source, migrated_connection):
    key = uuid.uuid4()
    chat.send(QUESTION, key)
    chat.identity.error = ConnectionError("synthetic outage")
    retry = chat.send(QUESTION, key)
    assert retry.status_code == 503
    assert retry.json() == TECHNICAL
    assert len(source.calls) == 1
    assert len(stored_rows(migrated_connection)) == 2


# I-8 through the API: a retry after an uncertain commit leaves exactly one turn.


class _UncertainCommitSession(Session):
    """Fails the next commit once: after it took effect (lost acknowledgement) or instead of it."""

    failure: str | None = None

    def commit(self) -> None:
        failure, self.failure = self.failure, None
        if failure == "lost_acknowledgement":
            super().commit()
        if failure is not None:
            raise OperationalError("COMMIT", {}, Exception("synthetic"))
        super().commit()


@pytest.mark.parametrize("failure", ["lost_acknowledgement", "not_committed"])
def test_a_retry_after_an_uncertain_commit_leaves_one_turn(
    migrated_connection, clock, caplog, failure
):
    caplog.set_level(logging.INFO)
    with _UncertainCommitSession(
        bind=migrated_connection, join_transaction_mode="create_savepoint"
    ) as session:
        source = FakeSource()
        chat = Chat(session, clock, source)
        key = uuid.uuid4()
        session.failure = failure

        first = chat.send(QUESTION, key)

        assert first.status_code == 503
        assert first.json() == TECHNICAL
        assert "reason=commit_unknown" in _failure_lines(caplog)[0]
        stored_after_failure = stored_rows(migrated_connection)
        assert len(stored_after_failure) == (2 if failure == "lost_acknowledgement" else 0)

        retry = chat.send(QUESTION, key)

        assert retry.status_code == 200
        rows = stored_rows(migrated_connection)
        assert [r["sequence"] for r in rows] == [1, 2]
        assert {r["request_key"] for r in rows} == {key}
        assert retry.json()["assistant_message"]["interaction_id"] == str(rows[1]["interaction_id"])
        if failure == "lost_acknowledgement":
            assert rows == stored_after_failure
            assert len(source.calls) == 1
        else:
            assert len(source.calls) == 2
