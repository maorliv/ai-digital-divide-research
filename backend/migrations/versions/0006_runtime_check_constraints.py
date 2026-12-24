"""Runtime state and timing constraints: check constraints and the single in-progress index.

Revision ID: 0006
Revises: 0005
"""

import sqlalchemy as sa
from alembic import op

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None

_STATES = "'not_started', 'in_progress', 'completed', 'timed_out', 'incomplete', 'failed'"

# (table, final constraint name, condition)
_CHECKS = (
    (
        "participation",
        "ck_participation_session_finished_not_before_locked",
        "session_finished_at >= locked_at",
    ),
    ("activity_progress", "ck_activity_progress_state_valid", f"state IN ({_STATES})"),
    (
        "activity_progress",
        "ck_activity_progress_started_requires_started_at",
        "state = 'not_started' OR started_at IS NOT NULL",
    ),
    (
        "activity_progress",
        "ck_activity_progress_completed_requires_end",
        "state <> 'completed' OR (ended_at IS NOT NULL AND duration_ms IS NOT NULL)",
    ),
    ("activity_progress", "ck_activity_progress_duration_not_negative", "duration_ms >= 0"),
    (
        "activity_progress",
        "ck_activity_progress_ended_not_before_started",
        "ended_at >= started_at",
    ),
)

# At most one in_progress activity per participation (Spec 03 design, Activity lifecycle).
_SINGLE_IN_PROGRESS_INDEX = "uq_activity_progress_single_in_progress"


def upgrade() -> None:
    for table, name, condition in _CHECKS:
        op.create_check_constraint(op.f(name), table, condition)
    op.create_index(
        op.f(_SINGLE_IN_PROGRESS_INDEX),
        "activity_progress",
        ["participation_id"],
        unique=True,
        postgresql_where=sa.text("state = 'in_progress'"),
    )


def downgrade() -> None:
    op.drop_index(op.f(_SINGLE_IN_PROGRESS_INDEX), table_name="activity_progress")
    for table, name, _ in reversed(_CHECKS):
        op.drop_constraint(op.f(name), table, type_="check")
