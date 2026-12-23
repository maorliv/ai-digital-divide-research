"""Researcher HTTP routes of the participants module (sync endpoints)."""

from typing import Annotated

from fastapi import Depends
from sqlalchemy.orm import Session

from app.core.database import get_session
from app.core.ids import EntityId
from app.core.routing import researcher_router
from app.modules.participants.experiments_seam import ExperimentsService, get_experiments_service
from app.modules.participants.schemas import AssignmentPreviewOut

DbSession = Annotated[Session, Depends(get_session)]
ExperimentsDep = Annotated[ExperimentsService, Depends(get_experiments_service)]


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
