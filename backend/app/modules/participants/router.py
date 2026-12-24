"""Researcher HTTP routes of the participants module (sync endpoints)."""

from typing import Annotated

from fastapi import Body, Depends, Response
from sqlalchemy.orm import Session

from app.core.clock import Clock, get_clock
from app.core.database import get_session
from app.core.ids import EntityId
from app.core.routing import researcher_router
from app.modules.participants import service
from app.modules.participants.experiments_seam import ExperimentsService, get_experiments_service
from app.modules.participants.schemas import (
    AssignmentPreviewOut,
    AssignmentRequest,
    AssignmentStepOut,
    AssignmentWriteOut,
    CreationOut,
    CreationRequest,
    ParticipantOverviewOut,
    ParticipantStateOut,
    PreviewPathOut,
    UnassignRequest,
)

DbSession = Annotated[Session, Depends(get_session)]
ExperimentsDep = Annotated[ExperimentsService, Depends(get_experiments_service)]
ClockDep = Annotated[Clock, Depends(get_clock)]


@researcher_router.get(
    "/experiments/{experiment_id}/assignment-preview", response_model=AssignmentPreviewOut
)
def assignment_preview(
    experiment_id: EntityId, db: DbSession, experiments: ExperimentsDep
) -> AssignmentPreviewOut:
    # The only response from which a freeze warning is built. ExperimentBusy and
    # ExperimentNotFound propagate to their mapped errors, with no partial data.
    preview = experiments.get_assignment_preview(db, experiment_id)
    return AssignmentPreviewOut.model_validate(preview)


@researcher_router.get(
    "/experiments/{experiment_id}/participant-overview", response_model=ParticipantOverviewOut
)
def participant_overview(
    experiment_id: EntityId, db: DbSession, experiments: ExperimentsDep
) -> ParticipantOverviewOut:
    # The preview establishes that the experiment exists and carries the frozen flag and the
    # per-path facts. Its confirmation is dropped here: the overview is never a source of one.
    preview = experiments.get_assignment_preview(db, experiment_id)
    roster = service.list_roster(db, experiment_id)
    return ParticipantOverviewOut(
        experiment_id=preview.experiment_id,
        frozen=preview.frozen,
        paths=[PreviewPathOut.model_validate(path) for path in preview.paths],
        participants=[ParticipantStateOut.model_validate(row) for row in roster],
    )


@researcher_router.post(
    "/experiments/{experiment_id}/participants",
    response_model=CreationOut,
    status_code=201,
    responses={200: {"model": CreationOut, "description": "Replay of an earlier creation"}},
)
def create_participant(
    experiment_id: EntityId,
    body: CreationRequest,
    response: Response,
    db: DbSession,
    experiments: ExperimentsDep,
    clock: ClockDep,
) -> CreationOut:
    result = service.create_participant(
        db, experiments, clock, experiment_id, body.request_id, body.path_id, body.confirmation
    )
    if result.replayed:
        response.status_code = 200
    return CreationOut(
        creation="replayed" if result.replayed else "created",
        replayed=result.replayed,
        participant_id=result.participant_id,
        code=result.code,
        assignment=(
            None
            if result.assignment is None
            else AssignmentStepOut.model_validate(result.assignment, from_attributes=True)
        ),
        observed_state=(
            None if result.state is None else ParticipantStateOut.model_validate(result.state)
        ),
    )


@researcher_router.put(
    "/participants/{participant_id}/assignment", response_model=AssignmentWriteOut
)
def assign_path(
    participant_id: EntityId,
    body: AssignmentRequest,
    db: DbSession,
    experiments: ExperimentsDep,
    clock: ClockDep,
) -> AssignmentWriteOut:
    expected = (
        body.expected_path_id if "expected_path_id" in body.model_fields_set else service.UNSET
    )
    state = service.assign_path(
        db, experiments, clock, participant_id, body.path_id, body.confirmation, expected
    )
    return AssignmentWriteOut(
        outcome="assigned", observed_state=ParticipantStateOut.model_validate(state)
    )


@researcher_router.delete(
    "/participants/{participant_id}/assignment", response_model=AssignmentWriteOut
)
def unassign_path(
    participant_id: EntityId,
    db: DbSession,
    clock: ClockDep,
    body: Annotated[UnassignRequest | None, Body()] = None,
) -> AssignmentWriteOut:
    expected = (
        body.expected_path_id
        if body is not None and "expected_path_id" in body.model_fields_set
        else service.UNSET
    )
    state = service.unassign_path(db, clock, participant_id, expected)
    return AssignmentWriteOut(
        outcome="unassigned", observed_state=ParticipantStateOut.model_validate(state)
    )
