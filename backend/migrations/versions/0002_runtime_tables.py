"""Runtime tables: participation, activity progress, submissions, interruptions.

Revision ID: 0002
Revises: 0001
"""

import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "participation",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("participant_id", sa.Uuid(), nullable=False),
        sa.Column("experiment_id", sa.Uuid(), nullable=False),
        sa.Column("path_id", sa.Uuid(), nullable=False),
        sa.Column("definition_ref", sa.Uuid(), nullable=False),
        sa.Column("locked_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("session_finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_participation")),
        sa.UniqueConstraint("participant_id", name=op.f("uq_participation_participant_id")),
    )
    op.create_table(
        "activity_progress",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("participation_id", sa.Uuid(), nullable=False),
        sa.Column("activity_id", sa.Uuid(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("task_id", sa.Uuid(), nullable=False),
        sa.Column("task_variant_id", sa.Uuid(), nullable=False),
        sa.Column("condition_id", sa.Uuid(), nullable=False),
        sa.Column("ai_access_allowed", sa.Boolean(), nullable=False),
        sa.Column("state", sa.String(length=16), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("ended_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("duration_ms", sa.BigInteger(), nullable=True),
        sa.Column("partial_output", sa.Text(), nullable=True),
        sa.Column("partial_output_received_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(
            ["participation_id"],
            ["participation.id"],
            name=op.f("fk_activity_progress_participation_id_participation"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_activity_progress")),
        sa.UniqueConstraint(
            "participation_id",
            "activity_id",
            name=op.f("uq_activity_progress_participation_activity"),
        ),
        sa.UniqueConstraint(
            "participation_id",
            "position",
            name=op.f("uq_activity_progress_participation_position"),
        ),
    )
    op.create_table(
        "submission",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("submission_id", sa.Uuid(), nullable=False),
        sa.Column("activity_progress_id", sa.Uuid(), nullable=False),
        sa.Column("participant_id", sa.Uuid(), nullable=False),
        sa.Column("activity_id", sa.Uuid(), nullable=False),
        sa.Column("raw_output", sa.Text(), nullable=False),
        sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("idempotency_key", sa.Uuid(), nullable=False),
        sa.Column("content_sha256", sa.String(length=64), nullable=False),
        sa.ForeignKeyConstraint(
            ["activity_progress_id"],
            ["activity_progress.id"],
            name=op.f("fk_submission_activity_progress_id_activity_progress"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_submission")),
        sa.UniqueConstraint(
            "activity_progress_id", name=op.f("uq_submission_activity_progress_id")
        ),
        sa.UniqueConstraint(
            "participant_id", "activity_id", name=op.f("uq_submission_participant_activity")
        ),
        sa.UniqueConstraint("submission_id", name=op.f("uq_submission_submission_id")),
    )
    op.create_table(
        "submission_interruption",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("activity_progress_id", sa.Uuid(), nullable=False),
        sa.Column("attempt_received_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["activity_progress_id"],
            ["activity_progress.id"],
            name=op.f("fk_submission_interruption_activity_progress_id_activity_progress"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_submission_interruption")),
    )
    op.create_index(
        op.f("ix_submission_interruption_activity_progress_id"),
        "submission_interruption",
        ["activity_progress_id"],
    )


def downgrade() -> None:
    op.drop_index(
        op.f("ix_submission_interruption_activity_progress_id"),
        table_name="submission_interruption",
    )
    op.drop_table("submission_interruption")
    op.drop_table("submission")
    op.drop_table("activity_progress")
    op.drop_table("participation")
