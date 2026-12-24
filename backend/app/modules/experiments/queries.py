"""Researcher reads and response builders for experiments, tasks and variants.

The researcher detail is built from the shared snapshot algorithm of `definition.py`.
"""

import logging

from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.ids import EntityId
from app.modules.experiments.definition import PathData, VariantData, read_definition
from app.modules.experiments.errors import StoredContentInvalid
from app.modules.experiments.models import (
    Activity,
    Condition,
    ExecutionPath,
    Experiment,
    Task,
    TaskVariant,
)
from app.modules.experiments.path_rules import (
    ActivitySnapshot,
    DefinitionSnapshot,
    PathIssue,
    PathSnapshot,
    VariantSnapshot,
    evaluate_path,
    is_assignable,
)
from app.modules.experiments.schemas import (
    ActivityOut,
    ConditionOut,
    ExperimentDetail,
    ExperimentSummary,
    PathIssueOut,
    PathOut,
    PathSummary,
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


def variant_out(task_type: str, variant: TaskVariant | VariantData) -> VariantOut:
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
    """The researcher detail, built from one accepted snapshot of `read_definition` alone."""
    snapshot = read_definition(db, experiment_id)
    rules = snapshot.rules_snapshot()
    paths = [_path_out(experiment_id, p, evaluate_path(rules, p.id)) for p in snapshot.paths]
    return ExperimentDetail(
        id=snapshot.experiment_id,
        name=snapshot.name,
        frozen=snapshot.frozen,
        updated_at=snapshot.updated_at,
        conditions=[
            ConditionOut(
                id=c.id,
                key=c.key,
                display_name=c.display_name,
                ai_access_allowed=c.ai_access_allowed,
            )
            for c in snapshot.conditions
        ],
        tasks=[
            TaskWithVariants(
                id=t.id,
                experiment_id=experiment_id,
                name=t.name,
                description=t.description,
                task_type=t.task_type,
                version=t.version,
                updated_at=t.updated_at,
                variants=[
                    variant_out(t.task_type, v) for v in snapshot.variants if v.task_id == t.id
                ],
            )
            for t in snapshot.tasks
        ],
        paths=paths,
        summary=PathSummary(
            path_count=len(paths),
            assignable_path_count=sum(1 for p in paths if p.assignable),
        ),
    )


def _path_out(experiment_id: EntityId, path: PathData, issues: list[PathIssue]) -> PathOut:
    return PathOut(
        id=path.id,
        experiment_id=experiment_id,
        name=path.name,
        version=path.version,
        updated_at=path.updated_at,
        activities=[
            ActivityOut(
                activity_id=a.id,
                position=a.position,
                task_variant_id=a.task_variant_id,
                condition_id=a.condition_id,
            )
            for a in path.activities
        ],
        assignable=is_assignable(issues),
        issues=[
            PathIssueOut(code=i.code, activity_id=i.activity_id, position=i.position)
            for i in issues
        ],
    )


def path_response(db: Session, path: ExecutionPath) -> PathOut:
    """The path with its report, from plain column reads of the caller's current transaction.

    Used inside the locked pass of a write, so the report equals what the write stored. Only
    this path's activities are loaded: evaluation does not depend on other paths.
    """
    activities = db.execute(
        select(Activity.id, Activity.position, Activity.task_variant_id, Activity.condition_id)
        .where(Activity.path_id == path.id)
        .order_by(Activity.position)
    ).all()
    variants = db.execute(
        select(
            TaskVariant.id,
            Task.task_type,
            TaskVariant.instructions,
            TaskVariant.scenario,
            TaskVariant.content,
        )
        .join(Task, Task.id == TaskVariant.task_id)
        .where(TaskVariant.experiment_id == path.experiment_id)
    ).all()
    condition_ids = db.scalars(
        select(Condition.id).where(Condition.experiment_id == path.experiment_id)
    ).all()
    snapshot = DefinitionSnapshot(
        variants={
            v.id: VariantSnapshot(v.id, v.task_type, v.instructions, v.scenario, v.content)
            for v in variants
        },
        condition_ids=frozenset(condition_ids),
        paths={
            path.id: PathSnapshot(
                path.id,
                [
                    ActivitySnapshot(a.id, a.position, a.task_variant_id, a.condition_id)
                    for a in activities
                ],
            )
        },
    )
    issues = evaluate_path(snapshot, path.id)
    return PathOut(
        id=path.id,
        experiment_id=path.experiment_id,
        name=path.name,
        version=path.version,
        updated_at=path.updated_at,
        activities=[
            ActivityOut(
                activity_id=a.id,
                position=a.position,
                task_variant_id=a.task_variant_id,
                condition_id=a.condition_id,
            )
            for a in activities
        ],
        assignable=is_assignable(issues),
        issues=[
            PathIssueOut(code=i.code, activity_id=i.activity_id, position=i.position)
            for i in issues
        ],
    )
