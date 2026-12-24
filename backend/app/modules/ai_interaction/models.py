"""Persistent model of the ai_interaction module (Spec 04, Batch 1).

One table of exact message records. There is deliberately no foreign key to
another module's table, no stored condition, experiment, submission or
delivered/displayed/read field, and no update or delete path. Timestamps come
from the injectable clock, so there is no server default.
"""

from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, Integer, Text, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.core.ids import EntityId


class InteractionRecord(Base):
    __tablename__ = "interaction_record"
    __table_args__ = (
        UniqueConstraint(
            "participant_id", "activity_id", "sequence", name="uq_interaction_sequence"
        ),
        UniqueConstraint(
            "participant_id",
            "activity_id",
            "request_key",
            "sender",
            name="uq_interaction_request",
        ),
        CheckConstraint("sequence >= 1", name="sequence_positive"),
        CheckConstraint("sender IN ('participant', 'assistant')", name="sender"),
        # Structural pairing check under atomic turns (LD-9).
        CheckConstraint(
            "(sender = 'participant' AND sequence % 2 = 1)"
            " OR (sender = 'assistant' AND sequence % 2 = 0)",
            name="parity",
        ),
        CheckConstraint("char_length(content) > 0", name="content"),
    )

    interaction_id: Mapped[EntityId] = mapped_column(Uuid, primary_key=True)
    participant_id: Mapped[EntityId] = mapped_column(Uuid, nullable=False)
    activity_id: Mapped[EntityId] = mapped_column(Uuid, nullable=False)
    sequence: Mapped[int] = mapped_column(Integer, nullable=False)
    sender: Mapped[str] = mapped_column(Text, nullable=False)
    # Stored exactly as supplied or produced; never trimmed or normalized.
    content: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    # Internal; the same value on both rows of a turn. Never exposed.
    request_key: Mapped[EntityId] = mapped_column(Uuid, nullable=False)
