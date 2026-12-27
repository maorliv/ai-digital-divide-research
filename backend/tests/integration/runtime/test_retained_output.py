"""The retained-output write path and late-submission rejection (Spec 03 task 5.3; Requirements
6.9, 7.6, 7.7, 7.9, 7.12, 7.13, 7.17 to 7.19). No V1 path reaches a terminal state, so the
activities are set to one directly with the dormant lifecycle functions."""

import logging
from datetime import timedelta

import pytest
from sqlalchemy import func, select
from sqlalchemy.exc import OperationalError

from app.core.ids import new_id
from app.modules.runtime.lifecycle import fail_activity, mark_incomplete, time_out
from app.modules.runtime.models import Submission
from app.modules.runtime.service import RuntimeService
from tests.integration.runtime.test_start_activity import _rows, _start
from tests.integration.runtime.test_start_activity import flow as flow  # noqa: F401
from tests.integration.runtime.test_submission_classification import KEY, _submit

DORMANT = {"failed": fail_activity, "incomplete": mark_incomplete, "timed_out": time_out}
TEXT = "late answer text"


def _service(session, clock, participants, experiments) -> RuntimeService:
    return RuntimeService(session, clock, participants, experiments)


def _end_first(session, clock, terminal):
    DORMANT[terminal](_rows(session)[0], clock.now() + timedelta(seconds=20))
    session.commit()
    return _rows(session)[0]


def _snapshot(row):
    return (row.state, row.started_at, row.ended_at, row.duration_ms)


def _submissions(db) -> int:
    return db.scalar(select(func.count()).select_from(Submission))


def _fail_second_commit(monkeypatch, session):
    """Fails the second commit of a submit call: the first ends the read snapshot before the
    row lock, the second is the retention write."""
    real_commit = session.commit
    calls = 0

    def commit():
        nonlocal calls
        calls += 1
        if calls < 2:
            return real_commit()
        monkeypatch.setattr(session, "commit", real_commit)
        raise OperationalError("COMMIT", {}, Exception("connection lost"))

    monkeypatch.setattr(session, "commit", commit)


@pytest.mark.parametrize("terminal", DORMANT)
def test_the_write_retains_output_separately_and_changes_no_state(
    client,
    session,
    flow,
    clock,
    participants,
    experiments,
    terminal,  # noqa: F811
):
    _start(client, flow)
    row = _end_first(session, clock, terminal)
    before = _snapshot(row)
    received_at = clock.now() + timedelta(minutes=1)
    service = _service(session, clock, participants, experiments)
    assert service.retain_output(row.id, TEXT, received_at) is True
    row = _rows(session)[0]
    assert (row.partial_output, row.partial_output_received_at) == (TEXT, received_at)
    assert _snapshot(row) == before
    assert _submissions(session) == 0


@pytest.mark.parametrize("state", ["not_started", "in_progress", "completed"])
def test_the_write_never_touches_an_activity_that_is_not_terminal(
    client,
    session,
    flow,
    clock,
    participants,
    experiments,
    state,  # noqa: F811
):
    _start(client, flow)
    if state == "completed":
        assert _submit(client, flow, flow.id(1), text="confirmed").status_code == 200
    position = 2 if state == "not_started" else 1
    row = _rows(session)[position - 1]
    before = _snapshot(row)
    service = _service(session, clock, participants, experiments)
    assert service.retain_output(row.id, TEXT, clock.now()) is False
    row = _rows(session)[position - 1]
    assert (row.partial_output, row.partial_output_received_at) == (None, None)
    assert _snapshot(row) == before
    if state == "completed":
        assert session.scalar(select(Submission.raw_output)) == "confirmed"


@pytest.mark.parametrize("terminal", DORMANT)
def test_a_late_submission_is_rejected_and_its_text_retained(
    client,
    session,
    flow,
    clock,
    terminal,  # noqa: F811
):
    _start(client, flow)
    before = _snapshot(_end_first(session, clock, terminal))
    clock.set(clock.now() + timedelta(minutes=2))
    response = _submit(client, flow, flow.id(1), text=TEXT)
    assert response.status_code == 409
    assert response.json()["detail"] == {"code": "activity_closed", "output_retained": True}
    assert _submissions(session) == 0
    row = _rows(session)[0]
    assert _snapshot(row) == before
    assert (row.partial_output, row.partial_output_received_at) == (TEXT, clock.now())
    # A retry is rejected the same way and still creates no submission.
    assert _submit(client, flow, flow.id(1), text=TEXT).status_code == 409
    assert _submissions(session) == 0
    assert [r.state for r in _rows(session)] == [terminal, "not_started", "not_started"]


@pytest.mark.parametrize("terminal", DORMANT)
def test_a_failing_write_is_never_reported_as_retained(
    client,
    session,
    flow,
    clock,
    monkeypatch,
    caplog,
    terminal,  # noqa: F811
):
    _start(client, flow)
    before = _snapshot(_end_first(session, clock, terminal))
    _fail_second_commit(monkeypatch, session)
    with caplog.at_level(logging.ERROR):
        response = _submit(client, flow, flow.id(1), text=TEXT)
    assert response.status_code == 409
    assert response.json()["detail"] == {"code": "activity_closed", "output_retained": False}
    row = _rows(session)[0]
    assert (row.partial_output, row.partial_output_received_at) == (None, None)
    assert _snapshot(row) == before
    assert _submissions(session) == 0
    assert "retained output not written" in caplog.text
    assert TEXT not in caplog.text


def test_a_failing_service_write_returns_false(
    client,
    session,
    flow,
    clock,
    participants,
    experiments,
    monkeypatch,  # noqa: F811
):
    _start(client, flow)
    row = _end_first(session, clock, "failed")

    def broken_commit():
        raise OperationalError("COMMIT", {}, Exception("connection lost"))

    service = _service(session, clock, participants, experiments)
    with monkeypatch.context() as patch:
        patch.setattr(session, "commit", broken_commit)
        assert service.retain_output(row.id, TEXT, clock.now()) is False
    assert _rows(session)[0].partial_output is None


def test_an_idempotent_retry_of_a_confirmed_submission_is_unaffected(
    client,
    session,
    flow,
    clock,  # noqa: F811
):
    _start(client, flow)
    first = _submit(client, flow, flow.id(1), text="confirmed")
    assert first.status_code == 200
    clock.set(clock.now() + timedelta(minutes=5))
    retry = _submit(client, flow, flow.id(1), text="confirmed")
    assert retry.status_code == 200
    assert retry.json() == first.json()
    assert _submit(client, flow, flow.id(1), text="other", key=new_id()).status_code == 409
    assert session.scalar(select(Submission.raw_output)) == "confirmed"
    assert session.scalar(select(Submission.idempotency_key)) == KEY
    assert [r.partial_output for r in _rows(session)] == [None, None, None]


def test_placeholder_keeps_only_the_latest_text_conditional_on_a6(
    client,
    session,
    flow,
    clock,
    participants,
    experiments,  # noqa: F811
):
    """Conditional on A6. This documents the provisional latest-only placeholder (PA-10). It
    does not claim that latest-only storage satisfies a per-version retention obligation,
    which `runtime-results-access.md` does not narrow. If A6 requires every received version,
    this test is replaced by one asserting that both writes are retained."""
    _start(client, flow)
    row = _end_first(session, clock, "timed_out")
    service = _service(session, clock, participants, experiments)
    assert service.retain_output(row.id, "first version", clock.now()) is True
    later = clock.now() + timedelta(seconds=30)
    assert service.retain_output(row.id, "second version", later) is True
    row = _rows(session)[0]
    assert (row.partial_output, row.partial_output_received_at) == ("second version", later)
