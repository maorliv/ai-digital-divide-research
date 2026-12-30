"""The only code that reads or writes `interaction_record` (design, Internal components).

Every query takes both the participant and the activity id, so none can omit one (6.1, 12.4).
The one exception is the `monitoring` read, which always takes the participant id and takes the
activity id when given (12.4). There is no update or delete (7.6, 7.8).
"""

from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app.core.ids import EntityId
from app.modules.ai_interaction.models import InteractionRecord
from app.modules.ai_interaction.schemas import InteractionRecordDto

PARTICIPANT = "participant"
ASSISTANT = "assistant"


@dataclass(frozen=True)
class TurnKey:
    participant_id: EntityId
    activity_id: EntityId
    request_key: EntityId


@dataclass(frozen=True)
class StoredMessage:
    interaction_id: EntityId
    sequence: int
    sender: str
    content: str
    created_at: datetime


@dataclass(frozen=True)
class ChatTurn:
    participant: StoredMessage
    assistant: StoredMessage


@dataclass(frozen=True)
class FoundTurn:
    """The records stored for one request key. A half is None only if a turn is incomplete,
    which atomic inserts rule out; the caller never fills it in."""

    participant: StoredMessage | None
    assistant: StoredMessage | None


def _message(record: InteractionRecord) -> StoredMessage:
    return StoredMessage(
        interaction_id=record.interaction_id,
        sequence=record.sequence,
        sender=record.sender,
        content=record.content,
        created_at=record.created_at,
    )


class InteractionRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def find_turn(self, key: TurnKey) -> FoundTurn | None:
        records = self.db.scalars(
            select(InteractionRecord).where(
                InteractionRecord.participant_id == key.participant_id,
                InteractionRecord.activity_id == key.activity_id,
                InteractionRecord.request_key == key.request_key,
            )
        ).all()
        if not records:
            return None
        by_sender = {record.sender: _message(record) for record in records}
        return FoundTurn(by_sender.get(PARTICIPANT), by_sender.get(ASSISTANT))

    def list_conversation(
        self, participant_id: EntityId, activity_id: EntityId
    ) -> list[StoredMessage]:
        records = self.db.scalars(
            select(InteractionRecord)
            .where(
                InteractionRecord.participant_id == participant_id,
                InteractionRecord.activity_id == activity_id,
            )
            .order_by(InteractionRecord.sequence)
        ).all()
        return [_message(record) for record in records]

    def list_records(
        self, participant_id: EntityId, activity_id: EntityId | None = None
    ) -> list[InteractionRecordDto]:
        query = select(InteractionRecord).where(InteractionRecord.participant_id == participant_id)
        if activity_id is not None:
            query = query.where(InteractionRecord.activity_id == activity_id)
        records = self.db.scalars(
            query.order_by(InteractionRecord.activity_id, InteractionRecord.sequence)
        ).all()
        return [
            InteractionRecordDto(
                interaction_id=record.interaction_id,
                participant_id=record.participant_id,
                activity_id=record.activity_id,
                sequence=record.sequence,
                sender=record.sender,  # validated against the Literal by the DTO
                content=record.content,
                created_at=record.created_at,
            )
            for record in records
        ]

    def lock_conversation(
        self, participant_id: EntityId, activity_id: EntityId, timeout_ms: int
    ) -> None:
        """Serialize the key re-check and sequence allocation of one conversation (LD-2).

        A transaction-level advisory lock, released by the commit or rollback. A wait longer
        than the lock timeout raises `lock_not_available`. A hash collision between two
        conversations only causes an unneeded wait; the unique constraints stay the guard.
        """
        self.db.execute(
            text("SELECT set_config('lock_timeout', :timeout, true)"),
            {"timeout": f"{timeout_ms}ms"},
        )
        self.db.execute(
            text("SELECT pg_advisory_xact_lock(hashtextextended(:conversation, 0))"),
            {"conversation": f"ai_interaction:{participant_id}:{activity_id}"},
        )

    def next_sequence(self, participant_id: EntityId, activity_id: EntityId) -> int:
        current = self.db.scalar(
            select(func.coalesce(func.max(InteractionRecord.sequence), 0)).where(
                InteractionRecord.participant_id == participant_id,
                InteractionRecord.activity_id == activity_id,
            )
        )
        return int(current) + 1

    def insert_turn(self, key: TurnKey, turn: ChatTurn) -> None:
        for message in (turn.participant, turn.assistant):
            self._insert(
                InteractionRecord(
                    interaction_id=message.interaction_id,
                    participant_id=key.participant_id,
                    activity_id=key.activity_id,
                    sequence=message.sequence,
                    sender=message.sender,
                    content=message.content,
                    created_at=message.created_at,
                    request_key=key.request_key,
                )
            )

    def _insert(self, record: InteractionRecord) -> None:
        self.db.add(record)
        self.db.flush()
