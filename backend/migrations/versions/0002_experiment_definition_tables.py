"""Experiment definition tables (Spec 01, Batch 1).

Revision ID: 0002
Revises: 0001
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def _timestamps() -> list[sa.Column]:
    return [
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    ]


def upgrade() -> None:
    op.create_table(
        "experiments",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("revision", sa.Integer(), nullable=False),
        sa.Column("frozen_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("definition_ref", sa.Uuid(), nullable=True),
        *_timestamps(),
        sa.PrimaryKeyConstraint("id", name="pk_experiments"),
        sa.UniqueConstraint("definition_ref", name="uq_experiments_definition_ref"),
        sa.CheckConstraint(
            "(frozen_at IS NULL) = (definition_ref IS NULL)",
            name=op.f("ck_experiments_frozen_matches_definition_ref"),
        ),
    )
    op.create_table(
        "conditions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("experiment_id", sa.Uuid(), nullable=False),
        sa.Column("key", sa.Text(), nullable=False),
        sa.Column("display_name", sa.Text(), nullable=False),
        sa.Column("ai_access_allowed", sa.Boolean(), nullable=False),
        *_timestamps(),
        sa.PrimaryKeyConstraint("id", name="pk_conditions"),
        sa.ForeignKeyConstraint(
            ["experiment_id"], ["experiments.id"], name="fk_conditions_experiment_id_experiments"
        ),
        sa.UniqueConstraint("id", "experiment_id", name="uq_conditions_id_experiment_id"),
        sa.UniqueConstraint("experiment_id", "key", name="uq_conditions_experiment_id_key"),
        sa.CheckConstraint("key IN ('ai', 'no_ai')", name=op.f("ck_conditions_key_allowed")),
        sa.CheckConstraint(
            "ai_access_allowed = (key = 'ai')", name=op.f("ck_conditions_flag_matches_key")
        ),
    )
    op.create_table(
        "tasks",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("experiment_id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("name_key", sa.Text(), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("task_type", sa.Text(), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        *_timestamps(),
        sa.PrimaryKeyConstraint("id", name="pk_tasks"),
        sa.ForeignKeyConstraint(
            ["experiment_id"], ["experiments.id"], name="fk_tasks_experiment_id_experiments"
        ),
        sa.UniqueConstraint("id", "experiment_id", name="uq_tasks_id_experiment_id"),
        sa.UniqueConstraint("experiment_id", "name_key", name="uq_tasks_experiment_id_name_key"),
    )
    op.create_table(
        "task_variants",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("task_id", sa.Uuid(), nullable=False),
        sa.Column("experiment_id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("name_key", sa.Text(), nullable=False),
        sa.Column("instructions", sa.Text(), nullable=False),
        sa.Column("scenario", sa.Text(), nullable=False),
        sa.Column("content", postgresql.JSONB(), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        *_timestamps(),
        sa.PrimaryKeyConstraint("id", name="pk_task_variants"),
        sa.ForeignKeyConstraint(
            ["task_id", "experiment_id"],
            ["tasks.id", "tasks.experiment_id"],
            name="fk_task_variants_task_id_tasks",
        ),
        sa.UniqueConstraint("id", "experiment_id", name="uq_task_variants_id_experiment_id"),
        sa.UniqueConstraint("task_id", "name_key", name="uq_task_variants_task_id_name_key"),
        sa.CheckConstraint(
            "jsonb_typeof(content) = 'object'", name=op.f("ck_task_variants_content_is_object")
        ),
    )
    op.create_table(
        "execution_paths",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("experiment_id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("name_key", sa.Text(), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        *_timestamps(),
        sa.PrimaryKeyConstraint("id", name="pk_execution_paths"),
        sa.ForeignKeyConstraint(
            ["experiment_id"],
            ["experiments.id"],
            name="fk_execution_paths_experiment_id_experiments",
        ),
        sa.UniqueConstraint("id", "experiment_id", name="uq_execution_paths_id_experiment_id"),
        sa.UniqueConstraint(
            "experiment_id", "name_key", name="uq_execution_paths_experiment_id_name_key"
        ),
    )
    op.create_table(
        "activities",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("path_id", sa.Uuid(), nullable=False),
        sa.Column("experiment_id", sa.Uuid(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("task_variant_id", sa.Uuid(), nullable=True),
        sa.Column("condition_id", sa.Uuid(), nullable=True),
        *_timestamps(),
        sa.PrimaryKeyConstraint("id", name="pk_activities"),
        sa.ForeignKeyConstraint(
            ["path_id", "experiment_id"],
            ["execution_paths.id", "execution_paths.experiment_id"],
            name="fk_activities_path_id_execution_paths",
        ),
        sa.ForeignKeyConstraint(
            ["task_variant_id", "experiment_id"],
            ["task_variants.id", "task_variants.experiment_id"],
            name="fk_activities_task_variant_id_task_variants",
        ),
        sa.ForeignKeyConstraint(
            ["condition_id", "experiment_id"],
            ["conditions.id", "conditions.experiment_id"],
            name="fk_activities_condition_id_conditions",
        ),
        sa.UniqueConstraint(
            "path_id",
            "position",
            name="uq_activities_path_id_position",
            deferrable=True,
            initially="DEFERRED",
        ),
        sa.CheckConstraint("position >= 1", name=op.f("ck_activities_position_positive")),
    )


def downgrade() -> None:
    for table in (
        "activities",
        "execution_paths",
        "task_variants",
        "tasks",
        "conditions",
        "experiments",
    ):
        op.drop_table(table)
