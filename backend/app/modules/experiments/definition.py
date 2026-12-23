"""Shared read algorithm for a definition that may still change (design, "Consistent reads").

`read_definition` loads one experiment into immutable plain-data dataclasses and accepts the
load only when the pair (`revision`, `frozen_at`) is equal before and after it. All queries
select plain columns, so the session identity map can neither leak earlier state into a read
nor hide a retry. The number of statements does not depend on the number of paths.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.ids import EntityId
from app.modules.experiments.errors import (
    ExperimentBusy,
    ExperimentNotFound,
    StoredDefinitionInvalid,
)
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
    PathSnapshot,
    VariantSnapshot,
)

MAX_READ_ATTEMPTS = 3
REQUIRED_CONDITION_KEYS = frozenset({"ai", "no_ai"})


@dataclass(frozen=True)
class ConditionData:
    id: EntityId
    key: str
    display_name: str
    ai_access_allowed: bool


@dataclass(frozen=True)
class TaskData:
    id: EntityId
    name: str
    description: str
    task_type: str
    version: int
    updated_at: datetime


@dataclass(frozen=True)
class VariantData:
    id: EntityId
    task_id: EntityId
    task_type: str
    name: str
    instructions: str
    scenario: str
    content: Mapping[str, Any]
    version: int
    updated_at: datetime


@dataclass(frozen=True)
class ActivityData:
    id: EntityId
    position: int
    task_variant_id: EntityId | None
    condition_id: EntityId | None


@dataclass(frozen=True)
class PathData:
    id: EntityId
    name: str
    version: int
    updated_at: datetime
    activities: Sequence[ActivityData]


@dataclass(frozen=True)
class ExperimentSnapshot:
    """One accepted state of an experiment definition."""

    experiment_id: EntityId
    revision: int
    frozen_at: datetime | None
    name: str
    updated_at: datetime
    conditions: Sequence[ConditionData]
    tasks: Sequence[TaskData]
    variants: Sequence[VariantData]
    paths: Sequence[PathData]

    @property
    def frozen(self) -> bool:
        return self.frozen_at is not None

    @property
    def confirmation(self) -> str:
        # Built from `revision` only, so it stays equal across a freeze of identical content.
        return f"{self.experiment_id}:{self.revision}"

    def rules_snapshot(self) -> DefinitionSnapshot:
        """The view `path_rules.evaluate_path` evaluates, from this snapshot alone."""
        return DefinitionSnapshot(
            variants={
                v.id: VariantSnapshot(v.id, v.task_type, v.instructions, v.scenario, v.content)
                for v in self.variants
            },
            condition_ids=frozenset(c.id for c in self.conditions),
            paths={
                p.id: PathSnapshot(
                    p.id,
                    [
                        ActivitySnapshot(a.id, a.position, a.task_variant_id, a.condition_id)
                        for a in p.activities
                    ],
                )
                for p in self.paths
            },
        )


@dataclass(frozen=True)
class _Row:
    revision: int
    frozen_at: datetime | None
    name: str
    updated_at: datetime

    @property
    def pair(self) -> tuple[int, datetime | None]:
        return (self.revision, self.frozen_at)


def _read_row(db: Session, experiment_id: EntityId) -> _Row:
    row = db.execute(
        select(
            Experiment.revision, Experiment.frozen_at, Experiment.name, Experiment.updated_at
        ).where(Experiment.id == experiment_id)
    ).one_or_none()
    if row is None:
        raise ExperimentNotFound
    return _Row(row.revision, row.frozen_at, row.name, row.updated_at)


@dataclass(frozen=True)
class _Rows:
    conditions: list
    tasks: list
    variants: list
    paths: list
    activities: list


def _fetch(db: Session, experiment_id: EntityId) -> _Rows:
    """Five fixed statements covering every path at once; each is fully materialized.

    Rows are returned unprocessed: cross-references are resolved only in `_build`, after the
    pair check, because a torn read can hold a variant whose task was not yet visible.
    """
    conditions = db.execute(
        select(Condition.id, Condition.key, Condition.display_name, Condition.ai_access_allowed)
        .where(Condition.experiment_id == experiment_id)
        .order_by(Condition.key)
    ).all()
    tasks = db.execute(
        select(
            Task.id,
            Task.name,
            Task.description,
            Task.task_type,
            Task.version,
            Task.updated_at,
        )
        .where(Task.experiment_id == experiment_id)
        .order_by(Task.created_at, Task.id)
    ).all()
    variants = db.execute(
        select(
            TaskVariant.id,
            TaskVariant.task_id,
            TaskVariant.name,
            TaskVariant.instructions,
            TaskVariant.scenario,
            TaskVariant.content,
            TaskVariant.version,
            TaskVariant.updated_at,
        )
        .where(TaskVariant.experiment_id == experiment_id)
        .order_by(TaskVariant.created_at, TaskVariant.id)
    ).all()
    paths = db.execute(
        select(
            ExecutionPath.id,
            ExecutionPath.name,
            ExecutionPath.version,
            ExecutionPath.updated_at,
        )
        .where(ExecutionPath.experiment_id == experiment_id)
        .order_by(ExecutionPath.created_at, ExecutionPath.id)
    ).all()
    activities = db.execute(
        select(
            Activity.id,
            Activity.path_id,
            Activity.position,
            Activity.task_variant_id,
            Activity.condition_id,
        )
        .where(Activity.experiment_id == experiment_id)
        .order_by(Activity.path_id, Activity.position)
    ).all()

    return _Rows(conditions, tasks, variants, paths, activities)


def _build(experiment_id: EntityId, row: _Row, rows: _Rows) -> ExperimentSnapshot:
    conditions, tasks, variants = rows.conditions, rows.tasks, rows.variants
    paths, activities = rows.paths, rows.activities
    task_types = {t.id: t.task_type for t in tasks}
    by_path: dict[EntityId, list[ActivityData]] = {}
    for a in activities:
        by_path.setdefault(a.path_id, []).append(
            ActivityData(a.id, a.position, a.task_variant_id, a.condition_id)
        )
    return ExperimentSnapshot(
        experiment_id=experiment_id,
        revision=row.revision,
        frozen_at=row.frozen_at,
        name=row.name,
        updated_at=row.updated_at,
        conditions=tuple(
            ConditionData(c.id, c.key, c.display_name, c.ai_access_allowed) for c in conditions
        ),
        tasks=tuple(
            TaskData(t.id, t.name, t.description, t.task_type, t.version, t.updated_at)
            for t in tasks
        ),
        variants=tuple(
            VariantData(
                v.id,
                v.task_id,
                task_types[v.task_id],
                v.name,
                v.instructions,
                v.scenario,
                v.content,
                v.version,
                v.updated_at,
            )
            for v in variants
        ),
        paths=tuple(
            PathData(p.id, p.name, p.version, p.updated_at, tuple(by_path.get(p.id, ())))
            for p in paths
        ),
    )


def _require_both_conditions(snapshot: ExperimentSnapshot) -> ExperimentSnapshot:
    if {c.key for c in snapshot.conditions} != REQUIRED_CONDITION_KEYS:
        raise StoredDefinitionInvalid
    return snapshot


def read_definition(db: Session, experiment_id: EntityId) -> ExperimentSnapshot:
    """Return one consistent snapshot, or raise the retryable `ExperimentBusy`.

    No lock is taken and the isolation level is not changed. A discarded attempt leaves no
    rows behind: the next attempt starts again from the first statement.
    """
    for _ in range(MAX_READ_ATTEMPTS):
        first = _read_row(db, experiment_id)
        rows = _fetch(db, experiment_id)
        if _read_row(db, experiment_id).pair == first.pair:
            return _require_both_conditions(_build(experiment_id, first, rows))
    raise ExperimentBusy


def read_definition_locked(db: Session, experiment_id: EntityId) -> ExperimentSnapshot:
    """The same queries in one pass, for a caller that holds the experiment row lock.

    Every writer takes that lock first, so nothing can commit between the statements and no
    pair check is needed.
    """
    row = _read_row(db, experiment_id)
    return _require_both_conditions(_build(experiment_id, row, _fetch(db, experiment_id)))
