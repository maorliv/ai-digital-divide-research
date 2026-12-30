"""Ordering of a chat request against the end of an activity (Spec 04 tasks 3.3 and 3.4).

Completion gate of S04-B03 (integration plan Section 5.3; XD-8, JD-2, DG-10): written before the
chat path. The decision point is the committed-state context read (design R1 to R6):

- I-17: a read before the submission commits authorizes the turn whatever its receipt time is
  against `ended_at`; a read after the commit is a Refusal with no row and no source call.
- I-9: a turn authorized before the commit is stored and returned even if the activity ends while
  the response is produced; every later send, retry and history request is refused.

The fake Runtime exposes the receipt (`ended_at`) and commit instants and offers ai_interaction
nothing but the context read, and the module source has no Runtime write path.
"""

import ast
import threading
import uuid
from datetime import timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from tests.fakes.ai_interaction import FakeIdentity, FakeRuntimeBoundary, FakeSource, full_app
from tests.integration.ai_interaction.conftest import CREDENTIAL, HEADERS, URL, stored_rows

MODULE = Path(__file__).resolve().parents[3] / "app" / "modules" / "ai_interaction"
REFUSED = {"detail": {"code": "chat_unavailable"}}
STEP = timedelta(seconds=1)


class Harness:
    def __init__(self, session, clock) -> None:
        self.clock = clock
        self.runtime = FakeRuntimeBoundary(clock)
        self.source = FakeSource()
        self.identity = FakeIdentity()
        self.participant_id = self.identity.issue(CREDENTIAL)
        # Runs between the receipt-time capture and the context read, so a test can place the
        # end boundary inside that window.
        self.during_identification = lambda: None
        self.client = TestClient(
            full_app(self._identify, self.runtime, session=session, clock=clock, source=self.source)
        )
        self.activity_id = uuid.uuid4()

    def _identify(self, credential: str):
        self.during_identification()
        return self.identity(credential)

    def send(self, content: str = "איך משווים בין שתי חבילות?", key: uuid.UUID | None = None):
        body = {"request_key": str(key or uuid.uuid4()), "content": content}
        return self.client.post(URL.format(self.activity_id), json=body, headers=HEADERS)

    def history(self):
        return self.client.get(URL.format(self.activity_id), headers=HEADERS)


@pytest.fixture
def harness(chat_session, clock):
    return Harness(chat_session, clock)


def _advance_and(clock, action):
    def run() -> None:
        clock.set(clock.now() + STEP)
        action()

    return run


def _assert_refused_without_effect(harness, connection, response):
    assert response.status_code == 403
    assert response.json() == REFUSED
    assert harness.source.calls == []
    assert stored_rows(connection) == []


@pytest.mark.parametrize("receipt", ["before_ended_at", "after_ended_at"])
def test_a_read_before_the_commit_authorizes_whatever_the_receipt_time(
    harness, migrated_connection, receipt
):
    """I-17, R1 and R3."""
    received_at = harness.clock.now()
    if receipt == "before_ended_at":
        # The submission is received after this request, but commits only after the read.
        harness.during_identification = _advance_and(
            harness.clock, harness.runtime.receive_submission
        )
    else:
        harness.runtime.receive_submission()
        harness.clock.set(harness.clock.now() + STEP)
        received_at = harness.clock.now()

    response = harness.send()

    assert response.status_code == 200
    assert harness.runtime.reads == [True]
    assert harness.runtime.committed_at is None
    rows = stored_rows(migrated_connection)
    assert [row["sender"] for row in rows] == ["participant", "assistant"]
    assert rows[0]["created_at"] == received_at
    if receipt == "before_ended_at":
        assert rows[0]["created_at"] < harness.runtime.ended_at
    else:
        assert rows[0]["created_at"] > harness.runtime.ended_at
    assert len(harness.source.calls) == 1


@pytest.mark.parametrize("receipt", ["before_ended_at", "after_commit"])
def test_a_read_after_the_commit_is_a_refusal_with_no_row_and_no_source_call(
    harness, migrated_connection, receipt
):
    """I-17, R2."""
    runtime = harness.runtime
    if receipt == "before_ended_at":
        # Received before the submission, read after its commit.
        def end_activity() -> None:
            runtime.receive_submission()
            runtime.commit_submission()

        harness.during_identification = _advance_and(harness.clock, end_activity)
    else:
        runtime.receive_submission()
        runtime.commit_submission()

    _assert_refused_without_effect(harness, migrated_connection, harness.send())
    assert runtime.reads == [False]


def test_a_turn_authorized_before_the_commit_is_stored_and_later_requests_are_refused(
    harness, migrated_connection
):
    """I-9, AP-17 and AP-18: the activity ends while the source is producing the reply."""
    release = threading.Event()
    harness.source.gate = lambda: release.wait(10)
    key = uuid.uuid4()
    content = "מה כדאי לבדוק כשמשווים חבילות?"
    outcome: dict = {}

    def send() -> None:
        outcome["response"] = harness.send(content, key)

    worker = threading.Thread(target=send)
    worker.start()
    assert harness.source.entered.wait(10)
    harness.clock.set(harness.clock.now() + STEP)
    harness.runtime.receive_submission()
    harness.runtime.commit_submission()
    harness.clock.set(harness.clock.now() + STEP)
    release.set()
    worker.join(10)
    assert not worker.is_alive()

    response = outcome["response"]
    assert response.status_code == 200
    rows = stored_rows(migrated_connection)
    assert [row["sequence"] for row in rows] == [1, 2]
    assert rows[1]["content"] == harness.source.reply
    assert response.json()["assistant_message"]["content"] == harness.source.reply
    # A late response: produced after the submission was received.
    assert rows[0]["created_at"] < harness.runtime.ended_at < rows[1]["created_at"]

    later = [
        harness.send("עוד שאלה"),
        harness.send(content, key),  # a retry of the stored turn
        harness.history(),
    ]
    for refused in later:
        assert refused.status_code == 403
        assert refused.json() == REFUSED
        assert harness.source.reply not in refused.text
    assert len(harness.source.calls) == 1
    assert stored_rows(migrated_connection) == rows
    assert harness.runtime.reads == [True, False, False, False]


def _runtime_references(tree: ast.AST) -> set[str]:
    found = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module and "runtime" in node.module:
            found.add(node.module)
        elif isinstance(node, ast.Import):
            found.update(alias.name for alias in node.names if "runtime" in alias.name)
        elif isinstance(node, ast.Constant) and isinstance(node.value, str):
            if node.value.startswith("app.modules.runtime"):
                found.add(node.value)
    return found


def test_the_module_has_no_runtime_write_path():
    """AP-18, R6: the only reach into Runtime is the context read through the gateway."""
    references = {}
    for path in MODULE.glob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        if found := _runtime_references(tree):
            references[path.name] = found
    assert references == {"gateways.py": {"app.modules.runtime.service"}}
    gateways = ast.parse((MODULE / "gateways.py").read_text(encoding="utf-8"))
    provider_calls = [
        node
        for node in ast.walk(gateways)
        if isinstance(node, ast.Call) and getattr(node.func, "id", None) == "_default"
    ]
    runtime_functions = {
        call.args[1].value
        for call in provider_calls
        if call.args[0].value == "app.modules.runtime.service"
    }
    assert runtime_functions == {"get_activity_context"}
