"""The chat turn (design: Chat turn, Retries, duplicates and concurrency; LD-1 to LD-3, LD-13).

One logical request yields at most one participant record and one assistant record. A failed
turn leaves nothing, and the stored text is the returned text. This module never calls a
Runtime write and never changes activity state, submission data or timing (10.1, 10.4, 10.5).
"""

from datetime import datetime

from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.clock import Clock
from app.core.ids import EntityId, new_id
from app.modules.ai_interaction.authorization import AuthorizedActivity
from app.modules.ai_interaction.errors import (
    InteractionStoreError,
    RequestKeyReuse,
    TechnicalFailure,
)
from app.modules.ai_interaction.mock_source import MockRequest, MockResponseSource, MockSourceError
from app.modules.ai_interaction.repository import (
    ASSISTANT,
    PARTICIPANT,
    ChatTurn,
    FoundTurn,
    InteractionRepository,
    StoredMessage,
    TurnKey,
)
from app.modules.ai_interaction.schemas import InteractionRecordDto, SendMessageRequest

# PostgreSQL SQLSTATE of a lock wait that exceeded lock_timeout.
LOCK_NOT_AVAILABLE = "55P03"
REQUEST_CONSTRAINT = "uq_interaction_request"


def build_turn(
    first_sequence: int,
    participant_content: str,
    assistant_content: str,
    received_at: datetime,
    responded_at: datetime,
) -> ChatTurn:
    """The two records of one turn (LD-3, LD-9). The participant row takes the odd sequence and
    the receipt time; the assistant row the next sequence and the time the response existed."""
    if first_sequence < 1 or first_sequence % 2 == 0:
        # Turns are always complete, so the next free sequence is odd.
        raise TechnicalFailure("incomplete_turn")
    return ChatTurn(
        participant=StoredMessage(
            interaction_id=new_id(),
            sequence=first_sequence,
            sender=PARTICIPANT,
            content=participant_content,
            created_at=received_at,
        ),
        assistant=StoredMessage(
            interaction_id=new_id(),
            sequence=first_sequence + 1,
            sender=ASSISTANT,
            content=assistant_content,
            created_at=responded_at,
        ),
    )


def _sqlstate(exc: Exception) -> str | None:
    return getattr(getattr(exc, "orig", None), "sqlstate", None)


def _constraint(exc: IntegrityError) -> str | None:
    diag = getattr(exc.orig, "diag", None)
    return getattr(diag, "constraint_name", None)


class ChatService:
    def __init__(
        self,
        db: Session,
        clock: Clock,
        source: MockResponseSource,
        lock_timeout_ms: int,
        repository: InteractionRepository | None = None,
    ) -> None:
        self.db = db
        self.clock = clock
        self.source = source
        self.lock_timeout_ms = lock_timeout_ms
        self.repository = repository or InteractionRepository(db)

    def send_message(
        self, auth: AuthorizedActivity, request: SendMessageRequest, received_at: datetime
    ) -> ChatTurn:
        """`auth` was obtained for this request only; a stored turn never replaces it (3.2)."""
        key = TurnKey(auth.participant_id, auth.activity_id, request.request_key)

        # Retry lookup: a read that ends before the source call, so no transaction is held
        # while the response is generated.
        try:
            stored = self.repository.find_turn(key)
            self.db.rollback()
        except SQLAlchemyError as exc:
            self._rollback()
            raise TechnicalFailure("read_failed") from exc
        if stored is not None:
            return self._replay(stored, request.content)

        # No committed turn yet. Overlapping requests with this key may all reach the source;
        # only the lock winner persists (not exactly-once generation, OD-4).
        try:
            reply = self.source.generate(MockRequest(content=request.content))
        except MockSourceError as exc:
            raise TechnicalFailure("generation_failed") from exc
        responded_at = self.clock.now()

        try:
            stored, turn = self._persist(
                key, request.content, reply.content, received_at, responded_at
            )
        except TechnicalFailure:
            self._rollback()
            raise
        except IntegrityError as exc:
            self._rollback()
            if _constraint(exc) != REQUEST_CONSTRAINT:
                # A sequence clash means the lock was bypassed. Never retried.
                raise TechnicalFailure("persist_failed") from exc
            stored = self._lookup_after_conflict(key, exc)
        except SQLAlchemyError as exc:
            self._rollback()
            reason = "lock_timeout" if _sqlstate(exc) == LOCK_NOT_AVAILABLE else "persist_failed"
            raise TechnicalFailure(reason) from exc
        if stored is not None:
            # Another request committed this key first: return its turn and drop our reply.
            return self._replay(stored, request.content)

        try:
            self.db.commit()
        except Exception as exc:
            # The commit may have taken effect. The client retries with the same key, and the
            # re-check under the lock resolves the outcome (AP-10).
            self._rollback()
            raise TechnicalFailure("commit_unknown") from exc
        # Built before the commit and returned only after it: the stored text is the reply.
        assert turn is not None
        return turn

    def get_history(self, auth: AuthorizedActivity) -> list[StoredMessage]:
        """The conversation of the identified participant in the authorized activity, ordered by
        sequence (6.1 to 6.4). A read only; a failed read is never an empty list."""
        try:
            messages = self.repository.list_conversation(auth.participant_id, auth.activity_id)
            self.db.rollback()
        except SQLAlchemyError as exc:
            self._rollback()
            raise TechnicalFailure("read_failed") from exc
        return messages

    def _persist(
        self,
        key: TurnKey,
        content: str,
        reply: str,
        received_at: datetime,
        responded_at: datetime,
    ) -> tuple[FoundTurn | None, ChatTurn | None]:
        """One transaction: lock, re-check the key, allocate, insert both rows. Not committed."""
        self.repository.lock_conversation(key.participant_id, key.activity_id, self.lock_timeout_ms)
        stored = self.repository.find_turn(key)
        if stored is not None:
            self.db.rollback()  # nothing was written; releases the lock
            return stored, None
        first = self.repository.next_sequence(key.participant_id, key.activity_id)
        turn = build_turn(first, content, reply, received_at, responded_at)
        self.repository.insert_turn(key, turn)
        return None, turn

    def _lookup_after_conflict(self, key: TurnKey, cause: IntegrityError) -> FoundTurn:
        """The key constraint caught a duplicate the lock should have prevented: run the replay
        lookup once instead of storing a second turn."""
        try:
            stored = self.repository.find_turn(key)
            self.db.rollback()
        except SQLAlchemyError as exc:
            self._rollback()
            raise TechnicalFailure("persist_failed") from exc
        if stored is None:
            raise TechnicalFailure("persist_failed") from cause
        return stored

    def _replay(self, stored: FoundTurn, content: str) -> ChatTurn:
        if stored.participant is None or stored.assistant is None:
            # Cannot happen under atomic inserts. The missing half is never fabricated.
            raise TechnicalFailure("incomplete_turn")
        if stored.participant.content != content:
            raise RequestKeyReuse()
        return ChatTurn(participant=stored.participant, assistant=stored.assistant)

    def _rollback(self) -> None:
        try:
            self.db.rollback()
        except Exception:
            # The original failure is the one reported.
            pass


# Public cross-module function (design, Interface provided to monitoring). It takes the caller's
# `Session` first and never commits, rolls back or closes it.


def list_interactions(
    db: Session, participant_id: EntityId, activity_id: EntityId | None = None
) -> list[InteractionRecordDto]:
    """Recorded messages for `monitoring` (`ai-interaction-records-access.md`), read-only.

    Ordered by activity, then sequence; the order of the activity groups carries no meaning
    (OD-12). There is no Runtime call and no access check, so history stays readable after the
    activity ends (12.10). An empty list also stands for unknown ids (12.5). A technical failure
    raises `InteractionStoreError` and is never an empty list (12.11).
    """
    try:
        return InteractionRepository(db).list_records(participant_id, activity_id)
    except SQLAlchemyError as exc:
        raise InteractionStoreError() from exc
