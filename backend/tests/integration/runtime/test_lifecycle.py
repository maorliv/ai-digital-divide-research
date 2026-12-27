"""Dormant terminal states on PostgreSQL and refresh stability (Spec 03 task 5.2; Requirements
3.6, 3.7, 3.25, 7.2, 7.4, 7.5, 7.14 to 7.16). No V1 path reaches a terminal state, so the tests
apply the dormant functions directly."""

from datetime import timedelta

import pytest
from sqlalchemy import func, select

from app.modules.runtime.lifecycle import (
    TransitionNotAllowed,
    fail_activity,
    mark_incomplete,
    time_out,
)
from app.modules.runtime.models import Submission
from tests.integration.runtime.test_start_activity import CODE, ENTRY, _rows, _start
from tests.integration.runtime.test_start_activity import flow as flow  # noqa: F401

DORMANT = {"failed": fail_activity, "incomplete": mark_incomplete, "timed_out": time_out}


def _timing(row):
    return (row.state, row.started_at, row.ended_at, row.duration_ms)


def _submissions(db) -> int:
    return db.scalar(select(func.count()).select_from(Submission))


@pytest.mark.parametrize("target", DORMANT)
@pytest.mark.parametrize("determinable", [True, False])
def test_a_dormant_transition_persists_without_fabricated_values(
    client,
    session,
    flow,
    clock,
    target,
    determinable,  # noqa: F811
):
    _start(client, flow)
    started_at = _rows(session)[0].started_at
    end = clock.now() + timedelta(seconds=90) if determinable else None
    DORMANT[target](_rows(session)[0], end)
    session.commit()
    expected = 90_000 if determinable else None
    assert _timing(_rows(session)[0]) == (target, started_at, end, expected)
    assert _submissions(session) == 0


@pytest.mark.parametrize("target", DORMANT)
def test_a_failure_before_the_start_persists_no_start(client, session, flow, target):  # noqa: F811
    _start(client, flow)
    second = _rows(session)[1]
    with pytest.raises(TransitionNotAllowed):
        DORMANT[target](second, None)
    session.commit()
    assert _timing(_rows(session)[1]) == ("not_started", None, None, None)


def _refresh(client, flow):  # noqa: F811
    """What a reload, a closed tab or a reconnection sends: re-entry, session and start."""
    client.post(ENTRY, json={"participant_code": CODE})
    headers = {"Authorization": f"Bearer {flow.credential}"}
    client.get("/api/v1/runtime/session", headers=headers)
    _start(client, flow)
    _start(client, flow, flow.id(1))


@pytest.mark.parametrize("terminal", [None, *DORMANT])
def test_a_refresh_never_changes_a_state(client, session, flow, clock, terminal):  # noqa: F811
    _start(client, flow)
    if terminal is not None:
        DORMANT[terminal](_rows(session)[0], clock.now() + timedelta(seconds=5))
        session.commit()
    before = [_timing(r) for r in _rows(session)]
    clock.set(clock.now() + timedelta(minutes=30))
    _refresh(client, flow)
    assert [_timing(r) for r in _rows(session)] == before
