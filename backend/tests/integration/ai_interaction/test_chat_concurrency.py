"""Concurrency and uncertain outcomes of the chat turn on real PostgreSQL (Spec 04 task 3.5).

Completion gate before Batch 3 merges (design, Decided mechanism). Threads use separate sessions
on a scratch database, so every commit is real:

- I-6: eight parallel requests with one key store one turn, and every response is that turn.
- I-7: eight parallel requests with different keys store sequences 1 to 16 as adjacent pairs.
- I-8: a lost commit acknowledgement, a commit that did not happen and an advisory lock held
  beyond the lock timeout each end with exactly one turn after a retry.
- I-15: a randomized mixed workload ends with the structural invariants intact.
"""

import random
import threading
import time
import uuid
from collections import defaultdict
from collections.abc import Iterator

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app.modules.ai_interaction.authorization import AuthorizedActivity
from app.modules.ai_interaction.errors import RequestKeyReuse, TechnicalFailure
from app.modules.ai_interaction.mock_source import MockRequest, MockResponse, MockSourceError
from app.modules.ai_interaction.repository import InteractionRepository
from app.modules.ai_interaction.router import get_chat_service
from app.modules.ai_interaction.schemas import SendMessageRequest
from app.modules.ai_interaction.service import ChatService
from tests.fakes.ai_interaction import FakeActivityContext, FakeIdentity, FakeSource, full_app
from tests.integration.ai_interaction.conftest import CREDENTIAL, HEADERS, URL

PARALLEL = 8
LOCK_TIMEOUT_MS = 3000
SHORT_LOCK_TIMEOUT_MS = 200
WAIT_S = 20


@pytest.fixture
def engine(test_database_url) -> Iterator:
    parsed = make_url(test_database_url)
    name = f"{parsed.database}_chat_{uuid.uuid4().hex[:8]}"
    admin = create_engine(parsed.set(database="postgres"), isolation_level="AUTOCOMMIT")
    with admin.connect() as conn:
        conn.execute(text(f'CREATE DATABASE "{name}"'))
    scratch = create_engine(parsed.set(database=name), pool_size=PARALLEL + 4)
    cfg = Config("alembic.ini")
    with scratch.begin() as conn:
        cfg.attributes["connection"] = conn
        command.upgrade(cfg, "head")
    try:
        yield scratch
    finally:
        scratch.dispose()
        with admin.connect() as conn:
            conn.execute(text(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)'))
        admin.dispose()


class _NumberedSource(FakeSource):
    """Every call produces a different reply, so a stored reply identifies its generator."""

    def __init__(self) -> None:
        super().__init__()
        self._counter = 0

    def generate(self, request: MockRequest) -> MockResponse:
        with self._lock:
            self._counter += 1
            reply = f"תשובה מספר {self._counter}"
            self.calls.append(request)
        if self.gate is not None:
            self.gate()
        return MockResponse(content=reply)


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


def _auth(participant_id=None, activity_id=None) -> AuthorizedActivity:
    return AuthorizedActivity(participant_id or uuid.uuid4(), activity_id or uuid.uuid4())


def _send(engine, clock, source, auth, key, content, *, session_cls=Session, failure=None):
    with session_cls(engine) as db:
        if failure is not None:
            db.failure = failure
        service = ChatService(db, clock, source, LOCK_TIMEOUT_MS)
        request = SendMessageRequest(request_key=key, content=content)
        return service.send_message(auth, request, clock.now())


def _parallel(jobs) -> list:
    outcomes: list = [None] * len(jobs)

    def run(index, job) -> None:
        try:
            outcomes[index] = ("ok", job())
        except Exception as exc:  # noqa: BLE001 - classified by the assertions
            outcomes[index] = (type(exc).__name__, exc)

    threads = [threading.Thread(target=run, args=(i, job)) for i, job in enumerate(jobs)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(WAIT_S)
    assert not any(thread.is_alive() for thread in threads)
    return outcomes


def _rows(engine) -> list[dict]:
    with engine.connect() as conn:
        return [
            dict(row._mapping)
            for row in conn.execute(
                text(
                    "SELECT interaction_id, participant_id, activity_id, sequence, sender,"
                    " content, request_key FROM interaction_record"
                    " ORDER BY participant_id, activity_id, sequence"
                )
            )
        ]


def _assert_structural_invariants(rows: list[dict]) -> None:
    """AP-6, AP-7, AP-11: complete turns, no gaps, adjacent pairs, one turn per key."""
    conversations = defaultdict(list)
    for row in rows:
        conversations[(row["participant_id"], row["activity_id"])].append(row)
    for records in conversations.values():
        assert [r["sequence"] for r in records] == list(range(1, len(records) + 1))
        assert len(records) % 2 == 0
        keys = []
        for message, answer in zip(records[::2], records[1::2], strict=True):
            assert (message["sender"], answer["sender"]) == ("participant", "assistant")
            assert message["request_key"] == answer["request_key"]
            keys.append(message["request_key"])
        assert len(keys) == len(set(keys))


def _ids(turn) -> tuple:
    return (turn.participant.interaction_id, turn.assistant.interaction_id)


def test_parallel_requests_with_one_key_store_one_turn_and_return_it(engine, clock):
    """I-6, AP-7, AP-8."""
    source = _NumberedSource()
    barrier = threading.Barrier(PARALLEL, timeout=WAIT_S)
    source.gate = barrier.wait
    auth, key, content = _auth(), uuid.uuid4(), "איך משווים בין חבילות?"

    outcomes = _parallel(
        [lambda: _send(engine, clock, source, auth, key, content) for _ in range(PARALLEL)]
    )

    assert [kind for kind, _ in outcomes] == ["ok"] * PARALLEL
    rows = _rows(engine)
    assert len(rows) == 2
    turns = [turn for _, turn in outcomes]
    assert {_ids(turn) for turn in turns} == {
        (rows[0]["interaction_id"], rows[1]["interaction_id"])
    }
    assert {turn.assistant.content for turn in turns} == {rows[1]["content"]}
    # Every request reached the source before any committed: several calls, one stored reply.
    assert len(source.calls) == PARALLEL
    _assert_structural_invariants(rows)

    source.gate = None
    replay = _send(engine, clock, source, auth, key, content)
    assert _ids(replay) == _ids(turns[0])
    assert len(source.calls) == PARALLEL
    assert _rows(engine) == rows


def test_parallel_requests_with_different_keys_get_adjacent_pairs(engine, clock):
    """I-7, AP-6, AP-11."""
    source = FakeSource()
    barrier = threading.Barrier(PARALLEL, timeout=WAIT_S)
    source.gate = barrier.wait
    auth = _auth()
    requests = [(uuid.uuid4(), f"שאלה {n}") for n in range(PARALLEL)]

    outcomes = _parallel(
        [lambda k=k, c=c: _send(engine, clock, source, auth, k, c) for k, c in requests]
    )

    assert [kind for kind, _ in outcomes] == ["ok"] * PARALLEL
    rows = _rows(engine)
    assert [r["sequence"] for r in rows] == list(range(1, 2 * PARALLEL + 1))
    _assert_structural_invariants(rows)
    by_key = {r["request_key"]: r for r in rows if r["sender"] == "participant"}
    for (key, content), (_, turn) in zip(requests, outcomes, strict=True):
        assert by_key[key]["content"] == content
        assert turn.participant.sequence == by_key[key]["sequence"]
        assert turn.assistant.sequence == turn.participant.sequence + 1


@pytest.mark.parametrize("failure", ["lost_acknowledgement", "not_committed"])
def test_a_retry_after_an_uncertain_commit_leaves_exactly_one_turn(engine, clock, failure):
    """I-8, AP-10."""
    source = FakeSource()
    auth, key, content = _auth(), uuid.uuid4(), "שאלה"

    with pytest.raises(TechnicalFailure) as caught:
        _send(
            engine,
            clock,
            source,
            auth,
            key,
            content,
            session_cls=_UncertainCommitSession,
            failure=failure,
        )
    assert caught.value.reason == "commit_unknown"
    after_failure = _rows(engine)
    assert len(after_failure) == (2 if failure == "lost_acknowledgement" else 0)

    retry = _send(engine, clock, source, auth, key, content)

    rows = _rows(engine)
    assert [r["sequence"] for r in rows] == [1, 2]
    assert _ids(retry) == (rows[0]["interaction_id"], rows[1]["interaction_id"])
    assert len(source.calls) == (1 if failure == "lost_acknowledgement" else 2)
    if failure == "lost_acknowledgement":
        assert rows == after_failure


def test_an_advisory_lock_held_beyond_the_timeout_is_a_503_then_a_retry_succeeds(engine, clock):
    """I-8: confirms that lock_timeout applies to advisory locks on the pinned PostgreSQL."""
    identity, context, source = FakeIdentity(), FakeActivityContext(), FakeSource()
    participant_id = identity.issue(CREDENTIAL)
    activity_id = uuid.uuid4()
    app = full_app(identity, context, clock=clock, source=source)

    def chat_service() -> Iterator[ChatService]:
        with Session(engine) as db:
            yield ChatService(db, clock, source, SHORT_LOCK_TIMEOUT_MS)

    app.dependency_overrides[get_chat_service] = chat_service
    client = TestClient(app)
    body = {"request_key": str(uuid.uuid4()), "content": "שאלה"}

    with Session(engine) as holder:
        InteractionRepository(holder).lock_conversation(participant_id, activity_id, 1000)
        started = time.monotonic()
        blocked = client.post(URL.format(activity_id), json=body, headers=HEADERS)
        elapsed = time.monotonic() - started
        holder.rollback()

    assert blocked.status_code == 503
    assert blocked.json() == {"detail": {"code": "technical_failure"}}
    assert elapsed < 5
    assert _rows(engine) == []

    retry = client.post(URL.format(activity_id), json=body, headers=HEADERS)

    assert retry.status_code == 200
    rows = _rows(engine)
    assert [r["sequence"] for r in rows] == [1, 2]
    assert len(source.calls) == 2


def test_the_lock_timeout_reason_is_reported(engine, clock):
    source = FakeSource()
    auth = _auth()
    with Session(engine) as holder:
        InteractionRepository(holder).lock_conversation(auth.participant_id, auth.activity_id, 1000)
        with Session(engine) as db:
            service = ChatService(db, clock, source, SHORT_LOCK_TIMEOUT_MS)
            request = SendMessageRequest(request_key=uuid.uuid4(), content="שאלה")
            with pytest.raises(TechnicalFailure) as caught:
                service.send_message(auth, request, clock.now())
        holder.rollback()
    assert caught.value.reason == "lock_timeout"
    assert _rows(engine) == []


class _WorkloadSource(FakeSource):
    """Deterministic per message; a message containing "fail" makes the source fail."""

    def generate(self, request: MockRequest) -> MockResponse:
        with self._lock:
            self.calls.append(request)
        if "fail" in request.content:
            raise MockSourceError("generation_failed")
        return MockResponse(content=f"תשובה ל־{request.content}")


def test_a_randomized_mixed_workload_keeps_the_invariants(engine, clock):
    """I-15: turns, retries, key reuse, source failures and uncertain commits in parallel."""
    source = _WorkloadSource()
    conversations = [_auth() for _ in range(3)]
    issued: list[tuple[AuthorizedActivity, uuid.UUID, str]] = []
    issued_lock = threading.Lock()
    returned: dict[uuid.UUID, set] = defaultdict(set)
    unexpected: list[BaseException] = []
    actions = ["new", "new", "retry", "reuse", "source_fails", "lost_ack", "not_committed"]

    def worker(seed: int) -> None:
        rng = random.Random(seed)
        for step in range(12):
            action = rng.choice(actions)
            session_cls, failure = Session, None
            with issued_lock:
                previous = rng.choice(issued) if issued else None
            if action in ("retry", "reuse") and previous is not None:
                auth, key, content = previous
                if action == "reuse":
                    content = f"{content} (שונה)"
            else:
                auth = rng.choice(conversations)
                key = uuid.uuid4()
                content = f"שאלה {seed}-{step}"
                if action == "source_fails":
                    content += " fail"
                elif action in ("lost_ack", "not_committed"):
                    session_cls = _UncertainCommitSession
                    failure = "lost_acknowledgement" if action == "lost_ack" else "not_committed"
                with issued_lock:
                    issued.append((auth, key, content))
            try:
                turn = _send(
                    engine,
                    clock,
                    source,
                    auth,
                    key,
                    content,
                    session_cls=session_cls,
                    failure=failure,
                )
                with issued_lock:
                    returned[key].add(_ids(turn))
            except (RequestKeyReuse, TechnicalFailure):
                pass
            except BaseException as exc:  # noqa: BLE001 - reported by the assertion below
                unexpected.append(exc)

    threads = [threading.Thread(target=worker, args=(seed,)) for seed in range(6)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(60)
    assert not any(thread.is_alive() for thread in threads)
    assert unexpected == []

    rows = _rows(engine)
    assert rows, "the workload stored no turn"
    _assert_structural_invariants(rows)
    stored = defaultdict(list)
    for row in rows:
        stored[row["request_key"]].append(row["interaction_id"])
    for key, ids in returned.items():
        # Every response for a key is the one stored turn for that key (AP-8).
        assert ids == {tuple(stored[key])}
    for row in rows:
        if row["sender"] == "assistant":
            assert "fail" not in row["content"]
