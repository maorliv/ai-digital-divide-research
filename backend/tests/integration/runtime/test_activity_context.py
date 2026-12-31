"""`get_activity_context` on PostgreSQL (Spec 03 task 10.1; Requirements 4.5, 4.6, 9.1 to 9.10).

The XD-8 tests use separate connections on a scratch database, so the context read sees only
committed state, as `ai_interaction`'s own session does.
"""

import threading
from datetime import datetime, timedelta

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.ids import new_id
from app.modules.runtime.errors import ActivityNotFound, NotAssigned
from app.modules.runtime.gateways import DefinitionRefNotFound, ParticipantNotFound, PathNotFound
from app.modules.runtime.models import ActivityProgress, Participation, Submission
from app.modules.runtime.schemas import ActivityContext
from app.modules.runtime.service import RuntimeService, get_activity_context
from tests.integration.runtime.test_start_activity import Flow, _rows, _ScratchDb, _start
from tests.integration.runtime.test_start_activity import flow as flow  # noqa: F401
from tests.integration.runtime.test_submission_classification import _submit


def _context(session, participants, experiments, flow, position):  # noqa: F811
    return get_activity_context(
        session, flow.participant_id, flow.id(position), participants, experiments
    )


def _row_counts(db: Session) -> tuple[int, int, int]:
    return tuple(
        db.scalar(select(func.count()).select_from(model))
        for model in (Participation, ActivityProgress, Submission)
    )


# The flow fixture's path has ai_access_allowed False, True, False.


def test_all_four_combinations_come_from_the_stored_rows(
    client,
    session,
    participants,
    experiments,
    flow,  # noqa: F811
):
    _start(client, flow)
    assert _context(session, participants, experiments, flow, 1) == ActivityContext(
        ai_access_allowed=False, activity_active=True
    )
    assert _context(session, participants, experiments, flow, 2) == ActivityContext(
        ai_access_allowed=True, activity_active=False
    )
    assert _context(session, participants, experiments, flow, 3) == ActivityContext(
        ai_access_allowed=False, activity_active=False
    )

    assert _submit(client, flow, flow.id(1), key=new_id()).status_code == 200
    _start(client, flow, flow.id(2))
    assert _context(session, participants, experiments, flow, 2) == ActivityContext(
        ai_access_allowed=True, activity_active=True
    )


def test_the_stored_value_decides_and_not_the_latest_definition(
    client,
    session,
    participants,
    experiments,
    flow,  # noqa: F811
):
    _start(client, flow)
    calls = experiments.calls["get_execution_path"]
    # Once rows exist, the path is never read again, so no definition can change the value.
    row = _rows(session)[1]
    assert row.ai_access_allowed is True
    experiments.raise_on["get_execution_path"] = RuntimeError("must not be read")

    assert _context(session, participants, experiments, flow, 2).ai_access_allowed is True
    assert experiments.calls["get_execution_path"] == calls
    assert participants.calls["get_assignment"] == 0


@pytest.mark.parametrize("state", ["completed", "timed_out", "incomplete", "failed"])
def test_only_in_progress_is_active(
    client,
    session,
    participants,
    experiments,
    flow,
    clock,
    state,  # noqa: F811
):
    _start(client, flow)
    row = _rows(session)[0]
    row.state = state
    row.ended_at = clock.now()
    row.duration_ms = 0
    session.commit()

    assert _context(session, participants, experiments, flow, 1) == ActivityContext(
        ai_access_allowed=False, activity_active=False
    )


def test_at_most_one_activity_is_active_at_every_step(
    client,
    session,
    participants,
    experiments,
    flow,  # noqa: F811
):
    def active_count():
        return sum(
            _context(session, participants, experiments, flow, p).activity_active for p in (1, 2, 3)
        )

    _start(client, flow)
    for position in (1, 2, 3):
        assert active_count() == 1
        assert _submit(client, flow, flow.id(position), key=new_id()).status_code == 200
        assert active_count() == 0
        if position < 3:
            _start(client, flow, flow.id(position + 1))


def test_an_activity_not_on_the_path_raises_activity_not_found(
    client,
    session,
    participants,
    experiments,
    flow,  # noqa: F811
):
    _start(client, flow)
    with pytest.raises(ActivityNotFound):
        get_activity_context(session, flow.participant_id, new_id(), participants, experiments)


def test_another_participants_activity_is_not_on_the_path(
    client,
    session,
    participants,
    experiments,
    flow,
    clock,  # noqa: F811
):
    _start(client, flow)
    other = Flow(participants, experiments, (True,))
    RuntimeService(session, clock, participants, experiments).start_current(
        other.participant_id, None
    )

    with pytest.raises(ActivityNotFound):
        get_activity_context(session, other.participant_id, flow.id(2), participants, experiments)


def test_the_result_holds_no_content_and_writes_nothing(
    client,
    session,
    participants,
    experiments,
    flow,  # noqa: F811
):
    _start(client, flow)
    before = [(r.state, r.started_at, r.ended_at, r.duration_ms) for r in _rows(session)]
    counts = _row_counts(session)

    result = _context(session, participants, experiments, flow, 1)

    assert result.model_dump() == {"ai_access_allowed": False, "activity_active": True}
    assert "text 1" not in repr(result)
    assert not (session.new or session.dirty or session.deleted)
    assert _row_counts(session) == counts
    assert [(r.state, r.started_at, r.ended_at, r.duration_ms) for r in _rows(session)] == before


# No participation row: `get_assignment` and, when locked, the locked path decide.


def test_an_unassigned_participant_gives_not_assigned(session, participants, experiments):
    participant_id = participants.add_participant("SYN-009")
    with pytest.raises(NotAssigned):
        get_activity_context(session, participant_id, new_id(), participants, experiments)


def test_an_unlocked_assignment_gives_not_assigned(
    session,
    participants,
    experiments,
    flow,  # noqa: F811
):
    with pytest.raises(NotAssigned):
        _context(session, participants, experiments, flow, 2)
    assert experiments.calls["get_execution_path"] == 0


def test_an_unknown_participant_gives_not_assigned(session, participants, experiments):
    with pytest.raises(NotAssigned):
        get_activity_context(session, new_id(), new_id(), participants, experiments)


def test_the_real_providers_are_used_by_default(session):
    # The test database holds no participants, so the real check reports the id as unknown.
    with pytest.raises(NotAssigned):
        get_activity_context(session, new_id(), new_id())


def test_a_locked_assignment_without_rows_reads_the_locked_path_and_writes_nothing(
    session,
    participants,
    experiments,
    flow,  # noqa: F811
):
    participants.lock_assignment(flow.participant_id)
    seen = []
    original = experiments.get_execution_path

    def spy(db, path_id, definition_ref):
        seen.append((db, path_id, definition_ref))
        return original(db, path_id, definition_ref)

    experiments.get_execution_path = spy

    assert _context(session, participants, experiments, flow, 2) == ActivityContext(
        ai_access_allowed=True, activity_active=False
    )
    assert _context(session, participants, experiments, flow, 1) == ActivityContext(
        ai_access_allowed=False, activity_active=False
    )
    assert seen[0] == (session, flow.path_id, flow.ref)
    assert _row_counts(session) == (0, 0, 0)
    assert participants.calls["lock_assignment"] == 1


def test_a_locked_assignment_without_rows_and_an_activity_off_the_path(
    session,
    participants,
    experiments,
    flow,  # noqa: F811
):
    participants.lock_assignment(flow.participant_id)
    with pytest.raises(ActivityNotFound):
        get_activity_context(session, flow.participant_id, new_id(), participants, experiments)
    assert _row_counts(session) == (0, 0, 0)


@pytest.mark.parametrize("failure", [RuntimeError("database unavailable"), TimeoutError()])
def test_a_technical_failure_of_get_assignment_propagates(
    session,
    participants,
    experiments,
    flow,
    failure,  # noqa: F811
):
    participants.raise_on["get_assignment"] = failure
    with pytest.raises(type(failure)):
        _context(session, participants, experiments, flow, 2)


@pytest.mark.parametrize(
    "failure", [RuntimeError("definitions unavailable"), PathNotFound(), DefinitionRefNotFound()]
)
def test_any_failure_of_get_execution_path_propagates(
    session,
    participants,
    experiments,
    flow,
    failure,  # noqa: F811
):
    participants.lock_assignment(flow.participant_id)
    experiments.raise_on["get_execution_path"] = failure
    with pytest.raises(type(failure)) as raised:
        _context(session, participants, experiments, flow, 2)
    assert not isinstance(raised.value, (NotAssigned, ActivityNotFound, ParticipantNotFound))
    assert _row_counts(session) == (0, 0, 0)


# XD-8: the committed-state read is the authorization decision point, not the receipt time.


@pytest.fixture
def scratch(test_database_url):
    db = _ScratchDb(test_database_url)
    yield db
    db.close()


class _HeldConfirmation:
    """Confirms a submission in its own connection and holds the transaction open after the
    state change until `commit` is called. `committed_at` is the instant the commit returned."""

    def __init__(self, scratch, clock, participants, experiments, flow, activity_id):
        self.in_transaction = threading.Event()
        self._release = threading.Event()
        self.committed_at: datetime | None = None
        self.result: object = None
        held = self

        class _Service(RuntimeService):
            def _finish_session_if_last(self, participation, row):
                super()._finish_session_if_last(participation, row)
                held.in_transaction.set()
                assert held._release.wait(10)

        def run(received_at):
            with Session(scratch.engine) as db:
                service = _Service(db, clock, participants, experiments)
                self.result = service.submit(
                    flow.participant_id, activity_id, new_id(), "answer", received_at
                )

        self._clock = clock
        self._thread = threading.Thread(target=run, args=(clock.now(),))

    def start(self) -> None:
        self._thread.start()
        assert self.in_transaction.wait(10)

    def commit(self) -> None:
        self._release.set()
        self._thread.join(10)
        assert not self._thread.is_alive()
        self.committed_at = self._clock.now()


class _ChatCaller:
    """Stands for `ai_interaction`: a chat request is received, then authorized by one fresh
    context read in its own session. `read_at` is the instant of that read."""

    def __init__(self, scratch, clock, participants, experiments):
        self._scratch = scratch
        self._clock = clock
        self._participants = participants
        self._experiments = experiments

    def receive(self) -> datetime:
        return self._clock.now()

    def authorize(self, participant_id, activity_id) -> tuple[datetime, bool]:
        read_at = self._clock.now()
        with Session(self._scratch.engine) as db:
            context = get_activity_context(
                db, participant_id, activity_id, self._participants, self._experiments
            )
        return read_at, context.ai_access_allowed and context.activity_active


def _started(scratch, clock, participants, experiments) -> Flow:
    started = Flow(participants, experiments, (True, False))
    with Session(scratch.engine) as db:
        RuntimeService(db, clock, participants, experiments).start_current(
            started.participant_id, None
        )
    return started


def _ended_at(scratch, activity_id) -> datetime | None:
    with Session(scratch.engine) as db:
        return db.scalar(
            select(ActivityProgress.ended_at).where(ActivityProgress.activity_id == activity_id)
        )


def _tick(clock) -> None:
    clock.set(clock.now() + timedelta(seconds=1))


def test_a_read_before_the_commit_authorizes_even_after_the_receipt_time(
    scratch, clock, participants, experiments
):
    started = _started(scratch, clock, participants, experiments)
    caller = _ChatCaller(scratch, clock, participants, experiments)
    _tick(clock)
    confirmation = _HeldConfirmation(
        scratch, clock, participants, experiments, started, started.id(1)
    )
    confirmation.start()

    _tick(clock)
    read_at, authorized = caller.authorize(started.participant_id, started.id(1))
    _tick(clock)
    confirmation.commit()

    ended_at = _ended_at(scratch, started.id(1))
    assert ended_at is not None and ended_at < read_at < confirmation.committed_at
    assert authorized is True
    assert caller.authorize(started.participant_id, started.id(1))[1] is False


def test_a_read_after_the_commit_refuses_a_request_received_before_the_end(
    scratch, clock, participants, experiments
):
    started = _started(scratch, clock, participants, experiments)
    caller = _ChatCaller(scratch, clock, participants, experiments)
    _tick(clock)
    received_at = caller.receive()
    _tick(clock)
    confirmation = _HeldConfirmation(
        scratch, clock, participants, experiments, started, started.id(1)
    )
    confirmation.start()
    _tick(clock)
    confirmation.commit()

    _tick(clock)
    read_at, authorized = caller.authorize(started.participant_id, started.id(1))

    ended_at = _ended_at(scratch, started.id(1))
    assert ended_at is not None
    # The request's own timestamp precedes the end, and it is still refused.
    assert received_at < ended_at < confirmation.committed_at < read_at
    assert authorized is False


def test_a_caller_session_that_loaded_the_row_earlier_sees_the_commit(
    scratch, clock, participants, experiments
):
    started = _started(scratch, clock, participants, experiments)
    with Session(scratch.engine) as db:
        # One open transaction throughout, so the loaded objects are never expired.
        loaded = db.scalars(select(ActivityProgress)).all()
        assert get_activity_context(
            db, started.participant_id, started.id(1), participants, experiments
        ).activity_active

        confirmation = _HeldConfirmation(
            scratch, clock, participants, experiments, started, started.id(1)
        )
        confirmation.start()
        assert get_activity_context(
            db, started.participant_id, started.id(1), participants, experiments
        ).activity_active
        confirmation.commit()

        # The identity map still holds the earlier state, and the read does not use it.
        assert any(row.state == "in_progress" for row in loaded)
        assert not get_activity_context(
            db, started.participant_id, started.id(1), participants, experiments
        ).activity_active
