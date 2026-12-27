"""`list_submissions` for `monitoring` (Spec 03 task 6.1; Requirements 8.1, 8.2, 8.3, 8.5, 8.8;
contract `runtime-results-access.md`)."""

from datetime import timedelta

import pytest
from sqlalchemy import select

from app.core.database import Base
from app.core.ids import new_id
from app.modules.runtime.gateways import ExecutionPath, PathActivity
from app.modules.runtime.models import (
    ActivityProgress,
    Participation,
    Submission,
    SubmissionInterruption,
)
from app.modules.runtime.schemas import SubmissionRecord
from app.modules.runtime.service import list_submissions
from tests.integration.runtime.test_start_activity import (
    ENTRY,
    Flow,
    _rows,
    _start,
    plain_content,
)
from tests.integration.runtime.test_start_activity import flow as flow  # noqa: F401
from tests.integration.runtime.test_submission_classification import _submit

CODE_2 = "SYN-002"


def _other_experiment_flow(client, participants, experiments) -> Flow:
    """A second participant on a one-activity path of another experiment."""
    other = Flow.__new__(Flow)
    other.participants, other.experiments = participants, experiments
    other.participant_id = participants.add_participant(CODE_2)
    other.experiment_id, other.path_id, other.ref = new_id(), new_id(), new_id()
    other.activities = (
        PathActivity(
            activity_id=new_id(),
            position=1,
            task_id=new_id(),
            task_variant_id=new_id(),
            condition_id=new_id(),
            ai_access_allowed=False,
        ),
    )
    experiments.add_path(
        other.path_id,
        other.ref,
        ExecutionPath(experiment_id=other.experiment_id, activities=other.activities),
    )
    experiments.add_content(other.activities[0].task_variant_id, other.ref, plain_content("o"))
    participants.assign(other.participant_id, other.experiment_id, other.path_id, other.ref)
    other.credential = client.post(ENTRY, json={"participant_code": CODE_2}).json()["credential"]
    return other


def _snapshot(db) -> dict[str, list[tuple]]:
    db.expire_all()
    return {
        model.__tablename__: sorted(
            tuple(getattr(obj, c.key) for c in model.__table__.columns)
            for obj in db.scalars(select(model))
        )
        for model in (Participation, ActivityProgress, Submission, SubmissionInterruption)
    }


def test_result_carries_the_contract_fields_from_the_stored_rows(
    client,
    session,
    flow,
    clock,  # noqa: F811
):
    _start(client, flow)
    clock.set(clock.now() + timedelta(seconds=2, milliseconds=500))
    assert _submit(client, flow, flow.id(1), text="  my answer\n").status_code == 200
    stored = session.scalar(select(Submission))
    activity = flow.activities[0]

    assert list_submissions(session) == [
        SubmissionRecord(
            experiment_id=flow.experiment_id,
            path_id=flow.path_id,
            definition_ref=flow.ref,
            task_variant_id=activity.task_variant_id,
            condition_id=activity.condition_id,
            participant_id=flow.participant_id,
            activity_id=activity.activity_id,
            submission_id=stored.submission_id,
            submitted_at=clock.now(),
            duration_ms=2500,
            raw_output="  my answer\n",
        )
    ]


def test_empty_results_are_valid_and_cover_ids_runtime_does_not_hold(
    client,
    session,
    flow,  # noqa: F811
):
    assert list_submissions(session) == []
    _start(client, flow)
    assert _submit(client, flow, flow.id(1)).status_code == 200

    assert list_submissions(session, participant_id=new_id()) == []
    assert list_submissions(session, experiment_id=new_id()) == []
    assert list_submissions(session, flow.experiment_id, new_id()) == []


def test_filters_and_order_by_submitted_at_then_submission_id(
    client,
    session,
    participants,
    experiments,
    flow,
    clock,  # noqa: F811
):
    other = _other_experiment_flow(client, participants, experiments)
    _start(client, flow)
    _start(client, other)
    clock.set(clock.now() + timedelta(seconds=1))
    assert _submit(client, other, other.id(1), key=new_id()).status_code == 200
    clock.set(clock.now() + timedelta(seconds=1))
    # Two submissions at the same server time, so the submission id decides their order.
    assert _submit(client, flow, flow.id(1), key=new_id()).status_code == 200
    _start(client, flow, flow.id(2))
    assert _submit(client, flow, flow.id(2), key=new_id()).status_code == 200

    everything = list_submissions(session)
    assert [r.activity_id for r in everything[:1]] == [other.id(1)]
    assert everything == sorted(everything, key=lambda r: (r.submitted_at, r.submission_id))
    assert everything[1].submitted_at == everything[2].submitted_at

    by_participant = list_submissions(session, participant_id=flow.participant_id)
    assert {r.activity_id for r in by_participant} == {flow.id(1), flow.id(2)}
    by_experiment = list_submissions(session, experiment_id=other.experiment_id)
    assert [(r.participant_id, r.experiment_id) for r in by_experiment] == [
        (other.participant_id, other.experiment_id)
    ]
    assert list_submissions(session, other.experiment_id, flow.participant_id) == []


def test_a_participant_who_has_not_finished_returns_only_confirmed_activities(
    client,
    session,
    flow,  # noqa: F811
):
    _start(client, flow)
    assert _submit(client, flow, flow.id(1), text="final").status_code == 200
    _start(client, flow, flow.id(2))
    # Retained output of activities that did not complete, in every non-confirmed state.
    rows = _rows(session)
    rows[1].state, rows[1].ended_at = "timed_out", rows[1].started_at
    rows[1].partial_output = "draft two"
    rows[2].state, rows[2].started_at = "incomplete", rows[1].started_at
    rows[2].partial_output = "draft three"
    session.flush()

    result = list_submissions(session, participant_id=flow.participant_id)
    assert [(r.activity_id, r.raw_output) for r in result] == [(flow.id(1), "final")]
    assert session.scalar(select(Participation.session_finished_at)) is None

    rows[1].state, rows[1].ended_at = "in_progress", None
    rows[2].state = "failed"
    session.flush()
    assert [r.activity_id for r in list_submissions(session)] == [flow.id(1)]


def test_reads_without_modifying_data_or_ending_the_callers_transaction(
    client,
    session,
    flow,
    monkeypatch,  # noqa: F811
):
    _start(client, flow)
    assert _submit(client, flow, flow.id(1)).status_code == 200
    _start(client, flow, flow.id(2))
    before = _snapshot(session)
    for method in ("commit", "rollback", "close"):
        monkeypatch.setattr(session, method, pytest.fail)

    list_submissions(session)
    list_submissions(session, flow.experiment_id, flow.participant_id)

    assert not session.new and not session.dirty and not session.deleted
    monkeypatch.undo()
    assert _snapshot(session) == before


def test_returns_dtos_and_no_orm_object(
    client,
    session,
    flow,  # noqa: F811
):
    _start(client, flow)
    assert _submit(client, flow, flow.id(1)).status_code == 200

    result = list_submissions(session)
    assert type(result) is list and len(result) == 1
    for record in result:
        assert type(record) is SubmissionRecord
        assert not any(isinstance(value, Base) for value in record.model_dump().values())
        assert not any(isinstance(value, Base) for value in vars(record).values())
