"""Runtime-owned tables (Spec 03 design, Data Models).

Identifiers of other modules' entities are stored as plain values without
foreign keys: runtime never reads or writes those modules' tables.
"""

from datetime import datetime

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.core.ids import EntityId, new_id

UtcDateTime = DateTime(timezone=True)

# The six-state set is stored in full although V1 reaches only the first three (design,
# Activity lifecycle).
ACTIVITY_STATES = ("not_started", "in_progress", "completed", "timed_out", "incomplete", "failed")
_STATE_LIST = ", ".join(f"'{s}'" for s in ACTIVITY_STATES)


class Participation(Base):
    __tablename__ = "participation"
    __table_args__ = (
        CheckConstraint(
            "session_finished_at >= locked_at", name="session_finished_not_before_locked"
        ),
    )

    id: Mapped[EntityId] = mapped_column(primary_key=True, default=new_id)
    # The only participant-identifying value runtime stores (Requirement 1.9).
    participant_id: Mapped[EntityId] = mapped_column(unique=True)
    # Copied from the lock_assignment result and never re-resolved.
    experiment_id: Mapped[EntityId]
    path_id: Mapped[EntityId]
    definition_ref: Mapped[EntityId]
    locked_at: Mapped[datetime] = mapped_column(UtcDateTime)
    session_finished_at: Mapped[datetime | None] = mapped_column(UtcDateTime)


class ActivityProgress(Base):
    __tablename__ = "activity_progress"
    __table_args__ = (
        UniqueConstraint(
            "participation_id", "activity_id", name="uq_activity_progress_participation_activity"
        ),
        UniqueConstraint(
            "participation_id", "position", name="uq_activity_progress_participation_position"
        ),
        CheckConstraint(f"state IN ({_STATE_LIST})", name="state_valid"),
        CheckConstraint(
            "state = 'not_started' OR started_at IS NOT NULL", name="started_requires_started_at"
        ),
        CheckConstraint(
            "state <> 'completed' OR (ended_at IS NOT NULL AND duration_ms IS NOT NULL)",
            name="completed_requires_end",
        ),
        CheckConstraint("duration_ms >= 0", name="duration_not_negative"),
        CheckConstraint("ended_at >= started_at", name="ended_not_before_started"),
        # Database backstop for the at-most-one in_progress invariant that ai_interaction
        # enforcement and the timing analysis rely on (design, Activity lifecycle). The start
        # sequence still upholds the invariant itself; this index only rejects a violation.
        Index(
            "uq_activity_progress_single_in_progress",
            "participation_id",
            unique=True,
            postgresql_where=text("state = 'in_progress'"),
        ),
    )

    id: Mapped[EntityId] = mapped_column(primary_key=True, default=new_id)
    participation_id: Mapped[EntityId] = mapped_column(ForeignKey("participation.id"))
    activity_id: Mapped[EntityId]
    position: Mapped[int]
    task_id: Mapped[EntityId]
    task_variant_id: Mapped[EntityId]
    condition_id: Mapped[EntityId]
    ai_access_allowed: Mapped[bool]
    state: Mapped[str] = mapped_column(String(16))
    started_at: Mapped[datetime | None] = mapped_column(UtcDateTime)
    ended_at: Mapped[datetime | None] = mapped_column(UtcDateTime)
    duration_ms: Mapped[int | None] = mapped_column(BigInteger)
    # Provisional placeholder for the latest retained text only (design PA-10). It is not
    # claimed to meet the retention obligation, which is not narrowed to the latest version;
    # the storage form depends on A6. Written only by `RuntimeService.retain_output`.
    partial_output: Mapped[str | None] = mapped_column(Text)
    partial_output_received_at: Mapped[datetime | None] = mapped_column(UtcDateTime)


class Submission(Base):
    __tablename__ = "submission"
    __table_args__ = (
        UniqueConstraint(
            "participant_id", "activity_id", name="uq_submission_participant_activity"
        ),
    )

    id: Mapped[EntityId] = mapped_column(primary_key=True, default=new_id)
    submission_id: Mapped[EntityId] = mapped_column(unique=True, default=new_id)
    activity_progress_id: Mapped[EntityId] = mapped_column(
        ForeignKey("activity_progress.id"), unique=True
    )
    participant_id: Mapped[EntityId]
    activity_id: Mapped[EntityId]
    raw_output: Mapped[str] = mapped_column(Text)
    submitted_at: Mapped[datetime] = mapped_column(UtcDateTime)
    idempotency_key: Mapped[EntityId]
    content_sha256: Mapped[str] = mapped_column(String(64))


class SubmissionInterruption(Base):
    """A server-observed recoverable submission failure. Holds no answer content."""

    __tablename__ = "submission_interruption"

    id: Mapped[EntityId] = mapped_column(primary_key=True, default=new_id)
    activity_progress_id: Mapped[EntityId] = mapped_column(
        ForeignKey("activity_progress.id"), index=True
    )
    attempt_received_at: Mapped[datetime] = mapped_column(UtcDateTime)
    created_at: Mapped[datetime] = mapped_column(UtcDateTime)
