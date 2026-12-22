"""Runtime-owned tables (Spec 03 design, Data Models).

Identifiers of other modules' entities are stored as plain values without
foreign keys: runtime never reads or writes those modules' tables.
"""

from datetime import datetime

from sqlalchemy import BigInteger, DateTime, ForeignKey, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.core.ids import EntityId, new_id

UtcDateTime = DateTime(timezone=True)


class Participation(Base):
    __tablename__ = "participation"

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
    # Provisional placeholder for the latest retained text only (design PA-10).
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
