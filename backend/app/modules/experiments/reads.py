"""Cross-module read functions under a definition reference (design, "Reading under a reference").

Every function takes the caller's `Session`, takes no lock, writes nothing and returns DTOs.
A reference is accepted only when it equals the `definition_ref` the owning experiment was
frozen with. A confirmation string, an unfrozen experiment and another experiment's reference
all fail the same way, so no read ever returns an empty success for a wrong reference.
"""

import logging
import uuid
from collections.abc import Collection

from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.ids import EntityId
from app.modules.experiments.definition import read_definition
from app.modules.experiments.errors import (
    DefinitionRefNotFound,
    PathNotFound,
    StoredContentInvalid,
    StoredDefinitionInvalid,
    TaskVariantNotFound,
)
from app.modules.experiments.models import (
    Condition,
    ExecutionPath,
    Experiment,
    Task,
    TaskVariant,
)
from app.modules.experiments.schemas import (
    DefinitionLabelsOut,
    ExecutionPathOut,
    PathActivityOut,
    TaskVariantContentOut,
)
from app.modules.experiments.task_types import TASK_TYPES

logger = logging.getLogger(__name__)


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


def _experiment_of_reference(db: Session, definition_ref: EntityId) -> EntityId:
    """The experiment frozen with this reference; anything else is not a reference."""
    # A confirmation string or other non-UUID value is never a reference.
    if not isinstance(definition_ref, uuid.UUID):
        raise DefinitionRefNotFound
    experiment_id = db.execute(
        select(Experiment.id).where(Experiment.definition_ref == definition_ref)
    ).scalar_one_or_none()
    if experiment_id is None:
        raise DefinitionRefNotFound
    return experiment_id


def get_task_variant_content(
    db: Session, task_variant_id: EntityId, definition_ref: EntityId
) -> TaskVariantContentOut:
    experiment_id = _experiment_of_reference(db, definition_ref)
    row = db.execute(
        select(
            TaskVariant.id,
            Task.task_type,
            TaskVariant.instructions,
            TaskVariant.scenario,
            TaskVariant.content,
        )
        .join(Task, Task.id == TaskVariant.task_id)
        .where(TaskVariant.id == task_variant_id, TaskVariant.experiment_id == experiment_id)
    ).one_or_none()
    if row is None:
        raise TaskVariantNotFound
    try:
        content = TASK_TYPES[row.task_type].content_model.model_validate(row.content)
    except (ValidationError, KeyError):
        # Ids only: the stored content is researcher-entered text.
        logger.error("stored variant content is invalid: variant_id=%s", row.id)
        raise StoredContentInvalid from None
    # Absent, not empty, when the researcher entered none (contract, "Absent and empty").
    if getattr(content, "source_materials", None) == "":
        content = content.model_copy(update={"source_materials": None})
    return TaskVariantContentOut(
        instructions=row.instructions,
        scenario=row.scenario or None,
        content=content,  # type: ignore[arg-type]
    )


def get_definition_labels(
    db: Session,
    *,
    experiment_ids: Collection[EntityId] = (),
    task_ids: Collection[EntityId] = (),
    variant_ids: Collection[EntityId] = (),
    condition_ids: Collection[EntityId] = (),
    path_ids: Collection[EntityId] = (),
    definition_ref: EntityId | None = None,
) -> DefinitionLabelsOut:
    """Display names keyed by id. Unknown ids are omitted. With a reference, only the
    entities of the referenced experiment are labelled."""
    scope = _experiment_of_reference(db, definition_ref) if definition_ref is not None else None
    labels: dict[EntityId, str] = {}
    for model, name_column, ids, owner_column in (
        (Experiment, Experiment.name, experiment_ids, Experiment.id),
        (Task, Task.name, task_ids, Task.experiment_id),
        (TaskVariant, TaskVariant.name, variant_ids, TaskVariant.experiment_id),
        (Condition, Condition.display_name, condition_ids, Condition.experiment_id),
        (ExecutionPath, ExecutionPath.name, path_ids, ExecutionPath.experiment_id),
    ):
        if not ids:
            continue
        statement = select(model.id, name_column).where(model.id.in_(list(ids)))
        if scope is not None:
            statement = statement.where(owner_column == scope)
        labels.update({row[0]: row[1] for row in db.execute(statement)})
    return DefinitionLabelsOut(labels=labels)
