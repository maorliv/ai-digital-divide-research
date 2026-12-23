"""Participant tables (Spec 02, Batch 1).

Revision ID: 0003
Revises: 0002
"""

import sqlalchemy as sa
from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "participants",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("experiment_id", sa.Uuid(), nullable=False),
        sa.Column("code", sa.Text(), nullable=False),
        sa.Column("assigned_path_id", sa.Uuid(), nullable=True),
        sa.Column("definition_ref", sa.Uuid(), nullable=True),
        sa.Column("assigned_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("locked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("creation_request_id", sa.Uuid(), nullable=False),
        sa.Column("creation_requested_path_id", sa.Uuid(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_participants"),
        sa.ForeignKeyConstraint(
            ["experiment_id"], ["experiments.id"], name="fk_participants_experiment_id_experiments"
        ),
        sa.ForeignKeyConstraint(
            ["assigned_path_id", "experiment_id"],
            ["execution_paths.id", "execution_paths.experiment_id"],
            name="fk_participants_assigned_path_id_execution_paths",
        ),
        sa.UniqueConstraint("code", name="uq_participants_code"),
        sa.UniqueConstraint(
            "experiment_id",
            "creation_request_id",
            name="uq_participants_experiment_id_creation_request_id",
        ),
        sa.CheckConstraint("code ~ '^[0-9]{6,12}$'", name=op.f("ck_participants_code_format")),
        sa.CheckConstraint(
            "(assigned_path_id IS NULL) = (definition_ref IS NULL)"
            " AND (assigned_path_id IS NULL) = (assigned_at IS NULL)",
            name=op.f("ck_participants_assignment_all_or_none"),
        ),
        sa.CheckConstraint(
            "locked_at IS NULL OR assigned_path_id IS NOT NULL",
            name=op.f("ck_participants_lock_requires_assignment"),
        ),
    )


def downgrade() -> None:
    op.drop_table("participants")
