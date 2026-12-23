"""Persistent model of the participants module (Spec 02, Batch 1).

Holds identity code and the current assignment only. No name, contact data,
free text, consent, progress, submission or interaction data. Rows are never
deleted, so identifiers and codes are never reused. Timestamps come from the
injectable clock, so there is deliberately no server default.
"""

from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKeyConstraint,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.core.ids import EntityId


class Participant(Base):
    __tablename__ = "participants"
    __table_args__ = (
        UniqueConstraint("code", name="uq_participants_code"),
        UniqueConstraint(
            "experiment_id",
            "creation_request_id",
            name="uq_participants_experiment_id_creation_request_id",
        ),
        # MATCH SIMPLE: an unassigned participant (null path) skips the check.
        ForeignKeyConstraint(
            ["assigned_path_id", "experiment_id"],
            ["execution_paths.id", "execution_paths.experiment_id"],
            name="fk_participants_assigned_path_id_execution_paths",
        ),
        ForeignKeyConstraint(
            ["experiment_id"], ["experiments.id"], name="fk_participants_experiment_id_experiments"
        ),
        CheckConstraint("code ~ '^[0-9]{6,12}$'", name="code_format"),
        CheckConstraint(
            "(assigned_path_id IS NULL) = (definition_ref IS NULL)"
            " AND (assigned_path_id IS NULL) = (assigned_at IS NULL)",
            name="assignment_all_or_none",
        ),
        CheckConstraint(
            "locked_at IS NULL OR assigned_path_id IS NOT NULL", name="lock_requires_assignment"
        ),
    )

    id: Mapped[EntityId] = mapped_column(Uuid, primary_key=True)
    experiment_id: Mapped[EntityId] = mapped_column(Uuid, nullable=False)
    code: Mapped[str] = mapped_column(Text, nullable=False)
    assigned_path_id: Mapped[EntityId | None] = mapped_column(Uuid)
    # Frozen definition reference; deliberately no foreign key.
    definition_ref: Mapped[EntityId | None] = mapped_column(Uuid)
    assigned_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    locked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    creation_request_id: Mapped[EntityId] = mapped_column(Uuid, nullable=False)
    # Only detects a reused request identifier; never read as an assignment.
    creation_requested_path_id: Mapped[EntityId | None] = mapped_column(Uuid)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
