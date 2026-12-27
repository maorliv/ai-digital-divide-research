"""`get_progress`: the known-participant check (provisional B1, Requirement 8.6) and the omission
of unstarted activities (provisional B8, Requirement 8.4). Both follow provisional decisions
(XD-4), so their tests live together and change with the decision."""

import pytest

from app.core.ids import new_id
from app.modules.runtime.gateways import NoAssignment, ParticipantNotFound
from app.modules.runtime.schemas import Progress
from app.modules.runtime.service import get_progress
from tests.integration.runtime.test_start_activity import _rows, _start
from tests.integration.runtime.test_start_activity import flow as flow  # noqa: F401
from tests.integration.runtime.test_submission_classification import _submit


def test_get_assignment_is_called_first_with_the_callers_session(
    session,
    participants,
    flow,
    monkeypatch,  # noqa: F811
):
    seen = []
    original = participants.get_assignment

    def spy(db, participant_id):
        seen.append((db, participant_id))
        return original(db, participant_id)

    monkeypatch.setattr(participants, "get_assignment", spy)
    get_progress(session, flow.participant_id, participants)

    assert seen == [(session, flow.participant_id)]


def test_an_assigned_participant_who_never_started_has_an_empty_result(
    session,
    participants,
    flow,  # noqa: F811
):
    assert get_progress(session, flow.participant_id, participants) == Progress(
        participant_id=flow.participant_id, activities=()
    )


def test_no_assignment_means_known_and_gives_an_empty_result(session, participants):
    participant_id = participants.add_participant("SYN-009")
    with pytest.raises(NoAssignment):
        participants.get_assignment(session, participant_id)

    progress = get_progress(session, participant_id, participants)
    assert progress == Progress(participant_id=participant_id, activities=())
    assert progress.session_finished_at is None


def test_an_unknown_participant_raises_participant_not_found(session, participants):
    with pytest.raises(ParticipantNotFound):
        get_progress(session, new_id(), participants)


def test_the_real_participants_provider_is_used_by_default(session):
    # The test database holds no participants, so the real check reports the id as unknown.
    with pytest.raises(ParticipantNotFound):
        get_progress(session, new_id())


@pytest.mark.parametrize("failure", [RuntimeError("database unavailable"), TimeoutError()])
def test_a_technical_failure_of_the_check_propagates_and_is_never_empty(
    client,
    session,
    participants,
    flow,
    failure,  # noqa: F811
):
    _start(client, flow)
    participants.raise_on["get_assignment"] = failure

    with pytest.raises(type(failure)):
        get_progress(session, flow.participant_id, participants)


def test_a_participation_without_a_started_activity_has_an_empty_result(
    client,
    session,
    participants,
    experiments,
    flow,  # noqa: F811
):
    # A content failure after the first start leaves every row not started (5.4).
    experiments.raise_on["get_task_variant_content"] = RuntimeError("content store down")
    assert _start(client, flow).status_code == 503
    assert {r.state for r in _rows(session)} == {"not_started"}

    assert get_progress(session, flow.participant_id, participants) == Progress(
        participant_id=flow.participant_id, activities=()
    )


def test_unstarted_activities_and_their_plan_copy_are_never_returned(
    client,
    session,
    participants,
    flow,  # noqa: F811
):
    _start(client, flow)
    assert _submit(client, flow, flow.id(1), key=new_id()).status_code == 200
    _start(client, flow, flow.id(2))

    progress = get_progress(session, flow.participant_id, participants)
    assert [(a.activity_id, a.position) for a in progress.activities] == [
        (flow.id(1), 1),
        (flow.id(2), 2),
    ]
    unstarted = flow.activities[2]
    dumped = repr(progress)
    for value in (unstarted.activity_id, unstarted.task_variant_id, unstarted.condition_id):
        assert str(value) not in dumped
