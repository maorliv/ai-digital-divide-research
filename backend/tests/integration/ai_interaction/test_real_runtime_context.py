"""Chat authorization against the real Runtime provider (regression, Maor's review of PR #83).

`RuntimeGateway` called `get_activity_context` without the request's session, so on the real app
every chat request failed with 503 `context_failed`, while the tests with a fake context passed.
Here no provider is faked: the participant enters, starts and submits through the Runtime
routes, and every chat request is authorized by the real `get_activity_context` on the
request's session (`shared-conventions.md`, decision 9), with the real `identify_participant`.
"""

import threading
import uuid
from collections.abc import Iterator
from dataclasses import dataclass

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, create_engine, event, text
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings, get_settings
from app.core.database import get_session
from app.main import create_app
from app.modules.ai_interaction.router import get_mock_source
from app.modules.experiments import service as real_experiments
from app.modules.experiments.seed import SEED_EXPERIMENT_ID, seed_experiments
from app.modules.participants import service as real_participants
from app.modules.runtime.router import get_release_scope
from tests.fakes.ai_interaction import FakeSource
from tests.integration.ai_interaction.conftest import URL
from tests.integration.participants.conftest import (  # noqa: F401  (fixture)
    NOW,
    Db,
    committed_engine,
)

SECRET = "r" * 32
RUNTIME = "/api/v1/runtime"
REFUSED = {"detail": {"code": "chat_unavailable"}}


@dataclass(frozen=True)
class Definition:
    experiment_id: uuid.UUID
    path_ids: tuple[uuid.UUID, uuid.UUID]
    ref: uuid.UUID


@pytest.fixture(scope="module")
def definition(committed_engine: Engine) -> Definition:  # noqa: F811
    """The Minimum seed experiment, frozen once for the module."""
    with Session(bind=committed_engine) as db:
        seed_experiments(db, "minimum")
        ref = uuid.uuid4()
        db.execute(
            text("UPDATE experiments SET frozen_at = :n, definition_ref = :r WHERE id = :i"),
            {"n": NOW, "r": ref, "i": SEED_EXPERIMENT_ID},
        )
        path_ids = db.scalars(
            text("SELECT id FROM execution_paths WHERE experiment_id = :i ORDER BY name_key"),
            {"i": SEED_EXPERIMENT_ID},
        ).all()
        db.commit()
    return Definition(SEED_EXPERIMENT_ID, (path_ids[0], path_ids[1]), ref)


@pytest.fixture(autouse=True)
def real_participants_on_test_db(monkeypatch, committed_engine: Engine) -> None:  # noqa: F811
    """The real provider, with a known secret and its lock sessions on the test database."""
    settings = get_settings().model_copy(update={"participant_credential_secret": SECRET})
    monkeypatch.setattr(real_participants, "get_settings", lambda: settings)
    monkeypatch.setattr(
        real_participants,
        "_lock_sessions",
        sessionmaker(bind=committed_engine, expire_on_commit=False),
    )


@pytest.fixture
def app(committed_engine: Engine):  # noqa: F811
    """The Full V1 composition of `main.py`. Only the session, release scope and mock source
    are set; the gateways keep their default bindings to the real providers."""
    sessions = sessionmaker(bind=committed_engine, expire_on_commit=False)

    def request_session() -> Iterator[Session]:
        with sessions() as session:
            yield session

    application = create_app(Settings(_env_file=None, release_scope="full"))
    application.dependency_overrides[get_session] = request_session
    # The clock stays the real one: the real Participants lock stamps the current time, and a
    # fixed earlier clock would end the session before its lock.
    application.dependency_overrides[get_release_scope] = lambda: "full"
    application.dependency_overrides[get_mock_source] = lambda: FakeSource()
    return application


@pytest.fixture
def client(app) -> TestClient:
    return TestClient(app)


@pytest.fixture
def db(committed_engine: Engine) -> Db:  # noqa: F811
    return Db(committed_engine)


class Participant:
    """A synthetic participant who uses only the participant HTTP routes."""

    def __init__(self, client: TestClient, db: Db, definition: Definition, path: int) -> None:
        self.client = client
        self.id = db.participant(
            definition.experiment_id, definition.path_ids[path], definition_ref=definition.ref
        )
        with Session(bind=db.engine) as session:
            path_view = real_experiments.get_execution_path(
                session, definition.path_ids[path], definition.ref
            )
        self.activities = [a.activity_id for a in path_view.activities]
        self.ai_access = [a.ai_access_allowed for a in path_view.activities]
        entry = client.post(
            f"{RUNTIME}/entry", json={"participant_code": db.participant_row(self.id).code}
        )
        assert entry.status_code == 200, entry.text
        self.headers = {"Authorization": f"Bearer {entry.json()['credential']}"}

    def start(self, expected: uuid.UUID | None = None) -> dict:
        """The first start names no activity; continuing names the next one."""
        body = {"expected_activity_id": str(expected)} if expected else {}
        response = self.client.post(
            f"{RUNTIME}/activities/current/start", json=body, headers=self.headers
        )
        assert response.status_code == 200, response.text
        return response.json()

    def post_submission(self, activity_id: uuid.UUID):
        return self.client.post(
            f"{RUNTIME}/activities/{activity_id}/submission",
            json={"raw_output": "synthetic answer"},
            headers={**self.headers, "Idempotency-Key": str(uuid.uuid4())},
        )

    def submit(self, activity_id: uuid.UUID) -> None:
        response = self.post_submission(activity_id)
        assert response.status_code == 200, response.text

    def history(self, activity_id: uuid.UUID):
        return self.client.get(URL.format(activity_id), headers=self.headers)

    def send(self, activity_id: uuid.UUID, content: str = "synthetic message"):
        body = {"request_key": str(uuid.uuid4()), "content": content}
        return self.client.post(URL.format(activity_id), json=body, headers=self.headers)

    def assert_refused(self, activity_id: uuid.UUID) -> None:
        for response in (self.history(activity_id), self.send(activity_id)):
            assert response.status_code == 403, response.text
            assert response.json() == REFUSED


def _records(engine: Engine, participant_id: uuid.UUID) -> list[tuple]:
    with engine.connect() as conn:
        return [
            tuple(row)
            for row in conn.execute(
                text(
                    "SELECT activity_id, sequence, sender, content FROM interaction_record"
                    " WHERE participant_id = :p ORDER BY activity_id, sequence"
                ),
                {"p": participant_id},
            )
        ]


# Path 0 of the Minimum seed: activity 1 without AI access, activity 2 with it.


def test_chat_and_history_are_served_in_the_active_activity_with_ai_access(client, db, definition):
    participant = Participant(client, db, definition, path=0)
    assert participant.ai_access == [False, True]
    first, second = participant.activities

    assert participant.start()["ai_access_allowed"] is False
    participant.submit(first)
    assert participant.start(second)["ai_access_allowed"] is True

    empty = participant.history(second)
    assert empty.status_code == 200, empty.text
    assert empty.json() == {"messages": []}

    sent = participant.send(second, "synthetic question")
    assert sent.status_code == 200, sent.text
    assert sent.json()["participant_message"]["content"] == "synthetic question"

    history = participant.history(second)
    assert history.status_code == 200, history.text
    assert [(m["sequence"], m["sender"]) for m in history.json()["messages"]] == [
        (1, "participant"),
        (2, "assistant"),
    ]
    assert [r[:3] for r in _records(db.engine, participant.id)] == [
        (second, 1, "participant"),
        (second, 2, "assistant"),
    ]


def test_chat_is_refused_wherever_runtime_does_not_allow_it(client, db, definition):
    participant = Participant(client, db, definition, path=0)
    first, second = participant.activities

    # Entered but not started: no locked assignment yet.
    participant.assert_refused(second)

    participant.start()
    # Active, without AI access.
    participant.assert_refused(first)
    # With AI access, not started yet.
    participant.assert_refused(second)

    participant.submit(first)
    participant.start(second)
    assert participant.send(second).status_code == 200
    # The previous, completed activity.
    participant.assert_refused(first)
    # Not on the participant's path.
    participant.assert_refused(uuid.uuid4())

    participant.submit(second)
    # Completed, history included.
    participant.assert_refused(second)

    # Only the one allowed turn was stored.
    assert [r[:3] for r in _records(db.engine, participant.id)] == [
        (second, 1, "participant"),
        (second, 2, "assistant"),
    ]


def test_an_activity_of_another_path_is_refused(client, db, definition):
    owner = Participant(client, db, definition, path=0)
    owner.start()
    owner.submit(owner.activities[0])
    owner.start(owner.activities[1])
    other = Participant(client, db, definition, path=1)
    other.start()

    # The owner's active AI activity is not on the other participant's path.
    other.assert_refused(owner.activities[1])
    assert _records(db.engine, other.id) == []


def test_an_unknown_credential_is_refused_before_any_context_read(client, db, definition):
    participant = Participant(client, db, definition, path=0)
    participant.headers = {"Authorization": "Bearer not-a-credential"}

    response = participant.history(participant.activities[1])

    assert response.status_code == 401
    assert response.json() == {"detail": {"code": "invalid_credential"}}


def test_a_failing_context_read_fails_closed(app, client, db, definition, committed_engine):  # noqa: F811
    participant = Participant(client, db, definition, path=0)
    participant.start()
    participant.submit(participant.activities[0])
    participant.start(participant.activities[1])

    # The request's session now points at a database that does not exist, so the real
    # `get_activity_context` raises a database error on its first read.
    broken = create_engine(committed_engine.url.set(database=f"missing_{uuid.uuid4().hex[:8]}"))

    def broken_session() -> Iterator[Session]:
        with Session(bind=broken) as session:
            yield session

    app.dependency_overrides[get_session] = broken_session
    try:
        for response in (
            participant.history(participant.activities[1]),
            participant.send(participant.activities[1]),
        ):
            assert response.status_code == 503, response.text
            assert response.json() == {"detail": {"code": "technical_failure"}}
    finally:
        broken.dispose()
    assert _records(db.engine, participant.id) == []


# I-17 against the real Runtime commit (Spec 04 task 7.1). `test_activity_end_ordering.py` covers
# the same rules with a fake boundary; here the end boundary is the real submission transaction.


class SubmissionCommitGate:
    """Request sessions that hold a Runtime submission transaction open just before its commit.

    The hold starts once the `submission` row is flushed, so `ended_at` is written but not yet
    committed, and a chat read in that window sees the committed state from before the
    submission. The gate only observes the session; it changes nothing Runtime writes.
    """

    def __init__(self, engine: Engine) -> None:
        self._sessions = sessionmaker(bind=engine, expire_on_commit=False)
        self.holding = threading.Event()
        self.release = threading.Event()

    def session(self) -> Iterator[Session]:
        with self._sessions() as session:
            event.listen(session, "after_flush", self._note_submission)
            event.listen(session, "before_commit", self._hold)
            yield session

    @staticmethod
    def _note_submission(session: Session, _flush_context: object) -> None:
        if any(getattr(obj, "__tablename__", None) == "submission" for obj in session.new):
            session.info["submission_flushed"] = True

    def _hold(self, session: Session) -> None:
        if session.info.pop("submission_flushed", False):
            self.holding.set()
            self.release.wait(10)


def _in_ai_activity(client, db, definition) -> tuple[Participant, uuid.UUID]:
    participant = Participant(client, db, definition, path=0)
    first, second = participant.activities
    participant.start()
    participant.submit(first)
    participant.start(second)
    return participant, second


def _participant_message_received_at(engine: Engine, participant_id: uuid.UUID):
    with engine.connect() as conn:
        return conn.scalar(
            text(
                "SELECT created_at FROM interaction_record"
                " WHERE participant_id = :p AND sender = 'participant'"
            ),
            {"p": participant_id},
        )


def _ended_at(engine: Engine, participant_id: uuid.UUID, activity_id: uuid.UUID):
    with engine.connect() as conn:
        return conn.scalar(
            text(
                "SELECT ap.ended_at FROM activity_progress ap"
                " JOIN participation p ON p.id = ap.participation_id"
                " WHERE p.participant_id = :p AND ap.activity_id = :a"
            ),
            {"p": participant_id, "a": activity_id},
        )


def test_a_chat_read_before_the_submission_commits_is_authorized(
    app,
    client,
    db,
    definition,
    committed_engine,  # noqa: F811
):
    """I-17 R1 and R3: the chat request is received after `ended_at`, inside the commit window,
    and is authorized because its context read sees the state before the commit. R4: once the
    commit is visible, no send, retry or history request returns content."""
    participant, activity = _in_ai_activity(client, db, definition)
    gate = SubmissionCommitGate(committed_engine)
    source = FakeSource()
    app.dependency_overrides[get_session] = gate.session
    app.dependency_overrides[get_mock_source] = lambda: source

    turn = {"request_key": str(uuid.uuid4()), "content": "synthetic question in the commit window"}
    outcome: dict = {}
    worker = threading.Thread(
        target=lambda: outcome.setdefault("response", participant.post_submission(activity))
    )
    worker.start()
    try:
        assert gate.holding.wait(10)
        sent = client.post(URL.format(activity), json=turn, headers=participant.headers)
    finally:
        gate.release.set()
        worker.join(10)
    assert not worker.is_alive()
    assert outcome["response"].status_code == 200, outcome["response"].text

    assert sent.status_code == 200, sent.text
    assert sent.json()["assistant_message"]["content"] == source.reply
    assert [r[1:3] for r in _records(db.engine, participant.id)] == [
        (1, "participant"),
        (2, "assistant"),
    ]
    ended_at = _ended_at(db.engine, participant.id, activity)
    assert ended_at is not None
    assert _participant_message_received_at(db.engine, participant.id) > ended_at
    assert len(source.calls) == 1

    participant.assert_refused(activity)
    retry = client.post(URL.format(activity), json=turn, headers=participant.headers)
    assert retry.status_code == 403, retry.text
    assert retry.json() == REFUSED
    assert len(source.calls) == 1
    assert len(_records(db.engine, participant.id)) == 2


def test_a_chat_read_after_the_submission_commits_is_refused(app, client, db, definition):
    """I-17 R2: the submission commits first, so the chat request is refused with no row and
    no source call."""
    participant, activity = _in_ai_activity(client, db, definition)
    source = FakeSource()
    app.dependency_overrides[get_mock_source] = lambda: source

    participant.submit(activity)

    participant.assert_refused(activity)
    assert source.calls == []
    assert _records(db.engine, participant.id) == []
