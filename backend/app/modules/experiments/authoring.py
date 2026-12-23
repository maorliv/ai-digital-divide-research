"""Researcher edit use cases and the write gateway of the experiments module.

`editable_experiment` is the only way definition content is edited. Every function here that
changes a task, a variant or the experiment name goes through it. Functions never commit:
the researcher route owns the transaction and commits as its last step.
"""

import unicodedata
from collections.abc import Iterator
from contextlib import contextmanager

import psycopg.errors
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError, OperationalError
from sqlalchemy.orm import Session

from app.core.clock import Clock
from app.core.ids import EntityId, new_id
from app.modules.experiments import queries
from app.modules.experiments.errors import (
    ExperimentBusy,
    ExperimentFrozen,
    ExperimentNotFound,
    PathNotFound,
    TaskNotFound,
    TaskVariantNotFound,
    field_validation_error,
)
from app.modules.experiments.models import (
    Activity,
    Condition,
    ExecutionPath,
    Experiment,
    Task,
    TaskVariant,
)
from app.modules.experiments.schemas import (
    ActivityIn,
    PathOut,
    PathSave,
    TaskCreate,
    TaskUpdate,
    VariantCreate,
    VariantUpdate,
)

LOCK_TIMEOUT = "5s"

# Hebrew display names of the two fixed conditions (key, flag, name).
CONDITIONS = (
    ("ai", True, "עם גישה לבינה מלאכותית"),
    ("no_ai", False, "ללא גישה לבינה מלאכותית"),
)

_TASK_NAME_CONSTRAINT = "uq_tasks_experiment_id_name_key"
_VARIANT_NAME_CONSTRAINT = "uq_task_variants_task_id_name_key"
_PATH_NAME_CONSTRAINT = "uq_execution_paths_experiment_id_name_key"


def name_key(name: str) -> str:
    """Uniqueness key: casefold of the trimmed, NFC-normalized name (design, `name_key`)."""
    return unicodedata.normalize("NFC", name.strip()).casefold()


@contextmanager
def editable_experiment(db: Session, experiment_id: EntityId, clock: Clock) -> Iterator[Experiment]:
    """Lock the experiment row, refuse a frozen one, and bump `revision` after the change.

    The frozen check precedes all service-level validation. The change itself runs in the
    caller's `with` block. When it raises, nothing is bumped and the route rolls back.
    """
    try:
        db.execute(text(f"SET LOCAL lock_timeout = '{LOCK_TIMEOUT}'"))
        experiment = db.execute(
            select(Experiment)
            .where(Experiment.id == experiment_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        ).scalar_one_or_none()
    except OperationalError as exc:
        if isinstance(exc.orig, psycopg.errors.LockNotAvailable):
            raise ExperimentBusy from None
        raise
    if experiment is None:
        raise ExperimentNotFound
    if experiment.frozen_at is not None:
        raise ExperimentFrozen
    yield experiment
    experiment.revision += 1
    experiment.updated_at = clock.now()
    db.flush()


def _flush_unique(db: Session, constraint: str) -> None:
    """Flush; an `IntegrityError` on the name constraint becomes a field-specific 422."""
    try:
        db.flush()
    except IntegrityError as exc:
        if getattr(getattr(exc.orig, "diag", None), "constraint_name", None) == constraint:
            raise field_validation_error("duplicate_name", "name") from None
        raise


def create_experiment(db: Session, name: str, clock: Clock) -> Experiment:
    """The only code that inserts an experiment and, with it, both of its conditions."""
    now = clock.now()
    experiment = Experiment(id=new_id(), name=name, revision=1, created_at=now, updated_at=now)
    db.add(experiment)
    db.flush()
    for key, allowed, display_name in CONDITIONS:
        db.add(
            Condition(
                id=new_id(),
                experiment_id=experiment.id,
                key=key,
                display_name=display_name,
                ai_access_allowed=allowed,
                created_at=now,
                updated_at=now,
            )
        )
    db.flush()
    return experiment


def rename_experiment(db: Session, experiment_id: EntityId, name: str, clock: Clock) -> Experiment:
    with editable_experiment(db, experiment_id, clock) as experiment:
        experiment.name = name
    return experiment


def create_task(db: Session, experiment_id: EntityId, data: TaskCreate, clock: Clock) -> Task:
    with editable_experiment(db, experiment_id, clock):
        now = clock.now()
        task = Task(
            id=new_id(),
            experiment_id=experiment_id,
            name=data.name,
            name_key=name_key(data.name),
            description=data.description,
            task_type=data.task_type,
            version=1,
            created_at=now,
            updated_at=now,
        )
        db.add(task)
        _flush_unique(db, _TASK_NAME_CONSTRAINT)
    return task


def _task_experiment_id(db: Session, task_id: EntityId) -> EntityId:
    experiment_id = db.scalar(select(Task.experiment_id).where(Task.id == task_id))
    if experiment_id is None:
        raise TaskNotFound
    return experiment_id


def update_task(db: Session, task_id: EntityId, data: TaskUpdate, clock: Clock) -> Task:
    with editable_experiment(db, _task_experiment_id(db, task_id), clock):
        task = db.get(Task, task_id, populate_existing=True)
        if task is None:
            raise TaskNotFound
        if data.name is not None:
            task.name = data.name
            task.name_key = name_key(data.name)
        if data.description is not None:
            task.description = data.description
        task.version += 1
        task.updated_at = clock.now()
        _flush_unique(db, _TASK_NAME_CONSTRAINT)
    return task


def _require_matching_type(task: Task, content_type: str) -> None:
    if content_type != task.task_type:
        raise field_validation_error("task_type_mismatch", "content", "task_type")


def create_variant(
    db: Session, task_id: EntityId, data: VariantCreate, clock: Clock
) -> TaskVariant:
    with editable_experiment(db, _task_experiment_id(db, task_id), clock) as experiment:
        task = db.get(Task, task_id, populate_existing=True)
        if task is None:
            raise TaskNotFound
        _require_matching_type(task, data.content.task_type)
        now = clock.now()
        variant = TaskVariant(
            id=new_id(),
            task_id=task.id,
            experiment_id=experiment.id,
            name=data.name,
            name_key=name_key(data.name),
            instructions=data.instructions,
            scenario=data.scenario,
            content=data.content.model_dump(mode="json"),
            version=1,
            created_at=now,
            updated_at=now,
        )
        db.add(variant)
        _flush_unique(db, _VARIANT_NAME_CONSTRAINT)
    return variant


def update_variant(
    db: Session, variant_id: EntityId, data: VariantUpdate, clock: Clock
) -> TaskVariant:
    experiment_id = db.scalar(select(TaskVariant.experiment_id).where(TaskVariant.id == variant_id))
    if experiment_id is None:
        raise TaskVariantNotFound
    with editable_experiment(db, experiment_id, clock):
        variant = db.get(TaskVariant, variant_id, populate_existing=True)
        if variant is None:
            raise TaskVariantNotFound
        if data.content is not None:
            task = db.get(Task, variant.task_id)
            assert task is not None
            _require_matching_type(task, data.content.task_type)
            variant.content = data.content.model_dump(mode="json")
        if data.name is not None:
            variant.name = data.name
            variant.name_key = name_key(data.name)
        if data.instructions is not None:
            variant.instructions = data.instructions
        if data.scenario is not None:
            variant.scenario = data.scenario
        variant.version += 1
        variant.updated_at = clock.now()
        _flush_unique(db, _VARIANT_NAME_CONSTRAINT)
    return variant


def create_path(db: Session, experiment_id: EntityId, name: str, clock: Clock) -> PathOut:
    """A new path is empty and linear; its report is `PATH_HAS_NO_ACTIVITIES`."""
    with editable_experiment(db, experiment_id, clock):
        now = clock.now()
        path = ExecutionPath(
            id=new_id(),
            experiment_id=experiment_id,
            name=name,
            name_key=name_key(name),
            version=1,
            created_at=now,
            updated_at=now,
        )
        db.add(path)
        _flush_unique(db, _PATH_NAME_CONSTRAINT)
        response = queries.path_response(db, path)
    return response


def _validate_activities(
    db: Session,
    experiment_id: EntityId,
    items: list[ActivityIn],
    existing: dict[EntityId, Activity],
) -> None:
    """Raise a 422 for the first bad item; the caller's transaction then persists nothing."""
    seen: set[EntityId] = set()
    for index, item in enumerate(items):
        if item.activity_id is None:
            continue
        # An id of another path is unknown here, so an `activity_id` never moves between paths.
        if item.activity_id not in existing:
            raise field_validation_error("unknown_activity_id", "activities", index, "activity_id")
        if item.activity_id in seen:
            raise field_validation_error(
                "duplicate_activity_id", "activities", index, "activity_id"
            )
        seen.add(item.activity_id)
    variant_ids = {i.task_variant_id for i in items if i.task_variant_id is not None}
    known_variants = set(
        db.scalars(
            select(TaskVariant.id).where(
                TaskVariant.experiment_id == experiment_id, TaskVariant.id.in_(variant_ids)
            )
        )
    )
    condition_ids = {i.condition_id for i in items if i.condition_id is not None}
    known_conditions = set(
        db.scalars(
            select(Condition.id).where(
                Condition.experiment_id == experiment_id, Condition.id.in_(condition_ids)
            )
        )
    )
    for index, item in enumerate(items):
        if item.task_variant_id is not None and item.task_variant_id not in known_variants:
            raise field_validation_error(
                "unknown_task_variant", "activities", index, "task_variant_id"
            )
        if item.condition_id is not None and item.condition_id not in known_conditions:
            raise field_validation_error("unknown_condition", "activities", index, "condition_id")


def save_path(db: Session, path_id: EntityId, data: PathSave, clock: Clock) -> PathOut:
    """Replace the name and the whole ordered activity list in the caller's one transaction."""
    experiment_id = db.scalar(
        select(ExecutionPath.experiment_id).where(ExecutionPath.id == path_id)
    )
    if experiment_id is None:
        raise PathNotFound
    with editable_experiment(db, experiment_id, clock):
        path = db.get(ExecutionPath, path_id, populate_existing=True)
        if path is None:
            raise PathNotFound
        existing = {
            a.id: a
            for a in db.scalars(
                select(Activity)
                .where(Activity.path_id == path_id)
                .execution_options(populate_existing=True)
            )
        }
        _validate_activities(db, experiment_id, data.activities, existing)
        now = clock.now()
        path.name = data.name
        path.name_key = name_key(data.name)
        path.version += 1
        path.updated_at = now
        kept = {i.activity_id for i in data.activities if i.activity_id is not None}
        for activity_id, activity in existing.items():
            if activity_id not in kept:
                db.delete(activity)
        for position, item in enumerate(data.activities, start=1):
            if item.activity_id is None:
                db.add(
                    Activity(
                        id=new_id(),
                        path_id=path_id,
                        experiment_id=experiment_id,
                        position=position,
                        task_variant_id=item.task_variant_id,
                        condition_id=item.condition_id,
                        created_at=now,
                        updated_at=now,
                    )
                )
            else:
                activity = existing[item.activity_id]
                activity.position = position
                activity.task_variant_id = item.task_variant_id
                activity.condition_id = item.condition_id
                activity.updated_at = now
        _flush_unique(db, _PATH_NAME_CONSTRAINT)
        response = queries.path_response(db, path)
    return response
