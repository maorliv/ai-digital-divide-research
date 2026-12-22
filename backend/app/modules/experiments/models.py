"""Persistent definition model of the experiments module (Spec 01, Batch 1).

Definition data only: no participant data, execution records, chat content,
model names or time limits. Timestamps are set by the service from the
injectable clock, so there is deliberately no server default.
"""

from datetime import datetime
from typing import Any

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKeyConstraint,
    Integer,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.core.ids import EntityId


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class Experiment(TimestampMixin, Base):
    __tablename__ = "experiments"
    __table_args__ = (
        UniqueConstraint("definition_ref", name="uq_experiments_definition_ref"),
        CheckConstraint(
            "(frozen_at IS NULL) = (definition_ref IS NULL)",
            name="frozen_matches_definition_ref",
        ),
    )

    id: Mapped[EntityId] = mapped_column(Uuid, primary_key=True)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    revision: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    frozen_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    definition_ref: Mapped[EntityId | None] = mapped_column(Uuid)


class Condition(TimestampMixin, Base):
    __tablename__ = "conditions"
    __table_args__ = (
        ForeignKeyConstraint(
            ["experiment_id"], ["experiments.id"], name="fk_conditions_experiment_id_experiments"
        ),
        UniqueConstraint("id", "experiment_id", name="uq_conditions_id_experiment_id"),
        UniqueConstraint("experiment_id", "key", name="uq_conditions_experiment_id_key"),
        CheckConstraint("key IN ('ai', 'no_ai')", name="key_allowed"),
        CheckConstraint("ai_access_allowed = (key = 'ai')", name="flag_matches_key"),
    )

    id: Mapped[EntityId] = mapped_column(Uuid, primary_key=True)
    experiment_id: Mapped[EntityId] = mapped_column(Uuid, nullable=False)
    key: Mapped[str] = mapped_column(Text, nullable=False)
    display_name: Mapped[str] = mapped_column(Text, nullable=False)
    ai_access_allowed: Mapped[bool] = mapped_column(Boolean, nullable=False)


class Task(TimestampMixin, Base):
    __tablename__ = "tasks"
    __table_args__ = (
        ForeignKeyConstraint(
            ["experiment_id"], ["experiments.id"], name="fk_tasks_experiment_id_experiments"
        ),
        UniqueConstraint("id", "experiment_id", name="uq_tasks_id_experiment_id"),
        UniqueConstraint("experiment_id", "name_key", name="uq_tasks_experiment_id_name_key"),
    )

    id: Mapped[EntityId] = mapped_column(Uuid, primary_key=True)
    experiment_id: Mapped[EntityId] = mapped_column(Uuid, nullable=False)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    name_key: Mapped[str] = mapped_column(Text, nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    # Validated against the task-type registry; no CHECK so a new type needs no migration.
    task_type: Mapped[str] = mapped_column(Text, nullable=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)


class TaskVariant(TimestampMixin, Base):
    __tablename__ = "task_variants"
    __table_args__ = (
        ForeignKeyConstraint(
            ["task_id", "experiment_id"],
            ["tasks.id", "tasks.experiment_id"],
            name="fk_task_variants_task_id_tasks",
        ),
        UniqueConstraint("id", "experiment_id", name="uq_task_variants_id_experiment_id"),
        UniqueConstraint("task_id", "name_key", name="uq_task_variants_task_id_name_key"),
        CheckConstraint("jsonb_typeof(content) = 'object'", name="content_is_object"),
    )

    id: Mapped[EntityId] = mapped_column(Uuid, primary_key=True)
    task_id: Mapped[EntityId] = mapped_column(Uuid, nullable=False)
    # Redundant with the task's experiment so composite foreign keys can pin it.
    experiment_id: Mapped[EntityId] = mapped_column(Uuid, nullable=False)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    name_key: Mapped[str] = mapped_column(Text, nullable=False)
    instructions: Mapped[str] = mapped_column(Text, nullable=False, default="")
    scenario: Mapped[str] = mapped_column(Text, nullable=False, default="")
    content: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)


class ExecutionPath(TimestampMixin, Base):
    __tablename__ = "execution_paths"
    __table_args__ = (
        ForeignKeyConstraint(
            ["experiment_id"],
            ["experiments.id"],
            name="fk_execution_paths_experiment_id_experiments",
        ),
        UniqueConstraint("id", "experiment_id", name="uq_execution_paths_id_experiment_id"),
        UniqueConstraint(
            "experiment_id", "name_key", name="uq_execution_paths_experiment_id_name_key"
        ),
    )

    id: Mapped[EntityId] = mapped_column(Uuid, primary_key=True)
    experiment_id: Mapped[EntityId] = mapped_column(Uuid, nullable=False)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    name_key: Mapped[str] = mapped_column(Text, nullable=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)


class Activity(TimestampMixin, Base):
    __tablename__ = "activities"
    __table_args__ = (
        # MATCH SIMPLE: a null variant or condition skips the check (draft activity).
        ForeignKeyConstraint(
            ["path_id", "experiment_id"],
            ["execution_paths.id", "execution_paths.experiment_id"],
            name="fk_activities_path_id_execution_paths",
        ),
        ForeignKeyConstraint(
            ["task_variant_id", "experiment_id"],
            ["task_variants.id", "task_variants.experiment_id"],
            name="fk_activities_task_variant_id_task_variants",
        ),
        ForeignKeyConstraint(
            ["condition_id", "experiment_id"],
            ["conditions.id", "conditions.experiment_id"],
            name="fk_activities_condition_id_conditions",
        ),
        # Deferred so a reorder inside one transaction does not collide.
        UniqueConstraint(
            "path_id",
            "position",
            name="uq_activities_path_id_position",
            deferrable=True,
            initially="DEFERRED",
        ),
        CheckConstraint("position >= 1", name="position_positive"),
    )

    id: Mapped[EntityId] = mapped_column(Uuid, primary_key=True)
    path_id: Mapped[EntityId] = mapped_column(Uuid, nullable=False)
    experiment_id: Mapped[EntityId] = mapped_column(Uuid, nullable=False)
    position: Mapped[int] = mapped_column(Integer, nullable=False)
    task_variant_id: Mapped[EntityId | None] = mapped_column(Uuid)
    condition_id: Mapped[EntityId | None] = mapped_column(Uuid)
