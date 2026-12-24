"""Cross-module read functions under a definition reference (design, "Reading under a reference").

Every function takes the caller's `Session`, takes no lock, writes nothing and returns DTOs.
A reference is accepted only when it equals the `definition_ref` the owning experiment was
frozen with. A confirmation string, an unfrozen experiment and another experiment's reference
all fail the same way, so no read ever returns an empty success for a wrong reference.
"""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.ids import EntityId
from app.modules.experiments.definition import read_definition
from app.modules.experiments.errors import (
    DefinitionRefNotFound,
    PathNotFound,
    StoredDefinitionInvalid,
)
from app.modules.experiments.models import ExecutionPath, Experiment
from app.modules.experiments.schemas import ExecutionPathOut, PathActivityOut


def get_execution_path(
    db: Session, path_id: EntityId, definition_ref: EntityId
) -> ExecutionPathOut:
    experiment_id = db.execute(
        select(ExecutionPath.experiment_id).where(ExecutionPath.id == path_id)
    ).scalar_one_or_none()
    if experiment_id is None:
        raise PathNotFound
    stored_ref = db.execute(
        select(Experiment.definition_ref).where(Experiment.id == experiment_id)
    ).scalar_one()
    if stored_ref is None or stored_ref != definition_ref:
        raise DefinitionRefNotFound
    snapshot = read_definition(db, experiment_id)
    task_of = {v.id: v.task_id for v in snapshot.variants}
    ai_allowed = {c.id: c.ai_access_allowed for c in snapshot.conditions}
    path = next((p for p in snapshot.paths if p.id == path_id), None)
    if path is None:
        raise PathNotFound
    activities = []
    for a in sorted(path.activities, key=lambda item: item.position):
        # A frozen path that was never assignable has no complete activity to deliver.
        if a.task_variant_id is None or a.condition_id is None:
            raise StoredDefinitionInvalid
        activities.append(
            PathActivityOut(
                activity_id=a.id,
                position=a.position,
                task_id=task_of[a.task_variant_id],
                task_variant_id=a.task_variant_id,
                condition_id=a.condition_id,
                ai_access_allowed=ai_allowed[a.condition_id],
            )
        )
    return ExecutionPathOut(experiment_id=experiment_id, activities=activities)
