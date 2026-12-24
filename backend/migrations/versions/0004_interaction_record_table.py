"""Interaction record table (Spec 04, Batch 1).

Revision ID: 0004
Revises: 0003
"""

import sqlalchemy as sa
from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "interaction_record",
        sa.Column("interaction_id", sa.Uuid(), nullable=False),
        sa.Column("participant_id", sa.Uuid(), nullable=False),
        sa.Column("activity_id", sa.Uuid(), nullable=False),
        sa.Column("sequence", sa.Integer(), nullable=False),
        sa.Column("sender", sa.Text(), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("request_key", sa.Uuid(), nullable=False),
        sa.PrimaryKeyConstraint("interaction_id", name="pk_interaction_record"),
        sa.UniqueConstraint(
            "participant_id", "activity_id", "sequence", name="uq_interaction_sequence"
        ),
        sa.UniqueConstraint(
            "participant_id",
            "activity_id",
            "request_key",
            "sender",
            name="uq_interaction_request",
        ),
        sa.CheckConstraint("sequence >= 1", name=op.f("ck_interaction_record_sequence_positive")),
        sa.CheckConstraint(
            "sender IN ('participant', 'assistant')", name=op.f("ck_interaction_record_sender")
        ),
        sa.CheckConstraint(
            "(sender = 'participant' AND sequence % 2 = 1)"
            " OR (sender = 'assistant' AND sequence % 2 = 0)",
            name=op.f("ck_interaction_record_parity"),
        ),
        sa.CheckConstraint("char_length(content) > 0", name=op.f("ck_interaction_record_content")),
    )


def downgrade() -> None:
    op.drop_table("interaction_record")
