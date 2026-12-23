"""Researcher reads and response builders for experiments, tasks and variants.

Paths are outside this batch. The detail read here issues a fixed number of queries and does
not yet use the shared snapshot algorithm of `definition.py`; that arrives with the path
batches, which add the data that needs a consistent view.
"""

import logging

from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.ids import EntityId
from app.modules.experiments.errors import ExperimentNotFound, StoredContentInvalid
from app.modules.experiments.models import Condition, Experiment, Task, TaskVariant
from app.modules.experiments.schemas import (
    ConditionOut,
    ExperimentDetail,
    ExperimentSummary,
    TaskOut,
    TaskWithVariants,
    VariantOut,
)
from app.modules.experiments.task_types import TASK_TYPES

logger = logging.getLogger(__name__)


def experiment_summary(experiment: Experiment) -> ExperimentSummary:
    return ExperimentSummary(
        id=experiment.id,
        name=experiment.name,
        frozen=experiment.frozen_at is not None,
        updated_at=experiment.updated_at,
    )


def task_out(task: Task) -> TaskOut:
    return TaskOut(
        id=task.id,
        experiment_id=task.experiment_id,
        name=task.name,
        description=task.description,
        task_type=task.task_type,
        version=task.version,
        updated_at=task.updated_at,
    )


def variant_out(task_type: str, variant: TaskVariant) -> VariantOut:
    spec = TASK_TYPES[task_type]
    try:
        content = spec.content_model.model_validate(variant.content)
    except ValidationError:
        # Ids only: the stored content is researcher-entered text.
        logger.error("stored variant content is invalid: variant_id=%s", variant.id)
        raise StoredContentInvalid from None
    return VariantOut(
        id=variant.id,
        task_id=variant.task_id,
        name=variant.name,
        instructions=variant.instructions,
        scenario=variant.scenario,
        content=content,  # type: ignore[arg-type]
        missing_fields=spec.missing_fields(variant.instructions, variant.scenario, content),
        version=variant.version,
        updated_at=variant.updated_at,
    )


def variant_response(db: Session, variant: TaskVariant) -> VariantOut:
    task_type = db.scalar(select(Task.task_type).where(Task.id == variant.task_id))
    assert task_type is not None
    return variant_out(task_type, variant)


def list_experiments(db: Session) -> list[ExperimentSummary]:
    rows = db.scalars(select(Experiment).order_by(Experiment.created_at, Experiment.id))
    return [experiment_summary(row) for row in rows]


def read_experiment_detail(db: Session, experiment_id: EntityId) -> ExperimentDetail:
    experiment = db.get(Experiment, experiment_id, populate_existing=True)
    if experiment is None:
        raise ExperimentNotFound
    conditions = db.scalars(
        select(Condition).where(Condition.experiment_id == experiment_id).order_by(Condition.key)
    ).all()
    tasks = db.scalars(
        select(Task)
        .where(Task.experiment_id == experiment_id)
        .order_by(Task.created_at, Task.id)
        .execution_options(populate_existing=True)
    ).all()
    variants = db.scalars(
        select(TaskVariant)
        .where(TaskVariant.experiment_id == experiment_id)
        .order_by(TaskVariant.created_at, TaskVariant.id)
        .execution_options(populate_existing=True)
    ).all()
    return ExperimentDetail(
        **experiment_summary(experiment).model_dump(),
        conditions=[
            ConditionOut(
                id=c.id,
                key=c.key,
                display_name=c.display_name,
                ai_access_allowed=c.ai_access_allowed,
            )
            for c in conditions
        ],
        tasks=[
            TaskWithVariants(
                **task_out(task).model_dump(),
                variants=[variant_out(task.task_type, v) for v in variants if v.task_id == task.id],
            )
            for task in tasks
        ],
    )
