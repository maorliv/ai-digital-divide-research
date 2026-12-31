"""Per-request enforcement (design, Per-request enforcement; Requirements 2 and 3)."""

from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.core.ids import EntityId
from app.modules.ai_interaction.errors import CHAT_UNAVAILABLE, INVALID_CREDENTIAL, Refusal
from app.modules.ai_interaction.gateways import ParticipantsGateway, RuntimeGateway


@dataclass(frozen=True)
class AuthorizedActivity:
    """The outcome of one request's authorization. Used for that request only, never cached.

    `participant_id` is the only identity used for queries and records (2.2).
    """

    participant_id: EntityId
    activity_id: EntityId


class ActivityAuthorizer:
    def __init__(self, participants: ParticipantsGateway, runtime: RuntimeGateway) -> None:
        self._participants = participants
        self._runtime = runtime

    def authorize(
        self, db: Session, credential: str | None, activity_id: EntityId
    ) -> AuthorizedActivity:
        """Identify, then read a fresh activity context. Every failure denies the request.

        The gateways turn the contract errors into a Refusal and any other error into a
        technical failure, so nothing here can fail open. `db` is the request's session; the
        context read is its first statement, so it sees committed state, and the chat service
        ends that read transaction with its own rollback or commit.
        """
        if not credential:
            raise Refusal(INVALID_CREDENTIAL)
        participant_id = self._participants.identify(credential)
        context = self._runtime.get_context(db, participant_id, activity_id)
        if not (context.ai_access_allowed and context.activity_active):
            raise Refusal(CHAT_UNAVAILABLE)
        return AuthorizedActivity(participant_id=participant_id, activity_id=activity_id)
