"""Runtime participant flow and the public cross-module functions."""

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.clock import Clock
from app.core.ids import EntityId
from app.modules.runtime.gateways import (
    ExecutionPath,
    ExperimentsGateway,
    LockedAssignment,
    NoAssignment,
    ParticipantNotFound,
    ParticipantsGateway,
)
from app.modules.runtime.models import ActivityProgress, Participation
from app.modules.runtime.schemas import EntryResponse, SessionStage, SessionState

_STAGE_BY_CANDIDATE_STATE: dict[str, SessionStage] = {
    "not_started": "ready_to_start",
    "in_progress": "in_progress",
}


class StartUnavailable(Exception):
    """The first start could not complete and started nothing (HTTP 503). Whether the
    assignment is locked is only guaranteed when the lock was acknowledged."""


class RuntimeService:
    """The participant flow over injected collaborators (design, Injected collaborators).

    Tests and the period before the providers exist pass contract-conforming fakes as the
    gateways. The real `participants` and `experiments` functions are wired in at the
    Minimum V1 integration checkpoint.
    """

    def __init__(
        self,
        db: Session,
        clock: Clock,
        participants: ParticipantsGateway,
        experiments: ExperimentsGateway,
    ) -> None:
        self.db = db
        self.clock = clock
        self.participants = participants
        self.experiments = experiments

    def enter(self, participant_code: str) -> EntryResponse:
        """Participant flow step 1. Requests no lock and writes nothing (Requirement 1.10).

        `UnknownParticipantCode` and `NoAssignment` propagate, so no credential is returned
        for them. The entry result's `definition_ref` is not kept, because a reassignment may
        still change it before the lock.
        """
        entry = self.participants.resolve_entry(self.db, participant_code)
        return EntryResponse(
            credential=entry.credential, session=self.session_state(entry.participant_id)
        )

    def session_state(self, participant_id: EntityId) -> SessionState:
        """The position derived from persisted states only, never from client input."""
        participation = self.db.scalar(
            select(Participation).where(Participation.participant_id == participant_id)
        )
        if participation is None:
            # The bootstrap state: the only state with `ready_to_start` and no activity id.
            return SessionState(stage="ready_to_start")
        activities = self.db.scalars(
            select(ActivityProgress)
            .where(ActivityProgress.participation_id == participation.id)
            .order_by(ActivityProgress.position)
        ).all()
        total = len(activities)
        # Finished only from the stored value, never from a count of submissions (2.12).
        if participation.session_finished_at is not None:
            return SessionState(stage="finished", total=total)
        candidate = next((a for a in activities if a.state != "completed"), None)
        if candidate is None:
            # Every activity completed without a finish value cannot be committed by the
            # submit sequence; nothing is startable, so it is reported as blocked.
            return SessionState(stage="blocked", total=total)
        return SessionState(
            stage=_STAGE_BY_CANDIDATE_STATE.get(candidate.state, "blocked"),
            current_activity_id=candidate.activity_id,
            position=candidate.position,
            total=total,
            activity_state=candidate.state,
        )

    def first_start(self, participant_id: EntityId) -> Participation:
        """Start sequence steps 1 to 2: lock, load the path, create the rows.

        Returns the existing participation when there is one, without calling the lock again.
        The lock is called with no local row lock held, and every value stored comes from its
        result, never from the entry result. `NoAssignment` propagates.
        """
        existing = self._participation(participant_id)
        if existing is not None:
            return existing
        try:
            locked = self.participants.lock_assignment(participant_id)
        except (NoAssignment, ParticipantNotFound):
            raise
        except Exception as exc:
            # The outcome is unknown: the lock may or may not have committed.
            raise StartUnavailable from exc
        path = self._load_path(locked)
        try:
            return self._create_rows(participant_id, locked, path)
        except IntegrityError:
            # A concurrent first call won the unique participant index.
            self.db.rollback()
            existing = self._participation(participant_id)
            if existing is None:
                raise
            return existing

    def _participation(self, participant_id: EntityId) -> Participation | None:
        return self.db.scalar(
            select(Participation).where(Participation.participant_id == participant_id)
        )

    def _load_path(self, locked: LockedAssignment) -> ExecutionPath:
        # The lock is acknowledged here, so any failure leaves it in place.
        try:
            path = self.experiments.get_execution_path(
                self.db, locked.assigned_path_id, locked.definition_ref
            )
        except Exception as exc:
            raise StartUnavailable from exc
        if not path.activities or path.experiment_id != locked.experiment_id:
            raise StartUnavailable
        return path

    def _create_rows(
        self, participant_id: EntityId, locked: LockedAssignment, path: ExecutionPath
    ) -> Participation:
        participation = Participation(
            participant_id=participant_id,
            experiment_id=locked.experiment_id,
            path_id=locked.assigned_path_id,
            definition_ref=locked.definition_ref,
            locked_at=locked.locked_at,
        )
        self.db.add(participation)
        self.db.flush()
        for activity in path.activities:
            self.db.add(
                ActivityProgress(
                    participation_id=participation.id,
                    activity_id=activity.activity_id,
                    position=activity.position,
                    task_id=activity.task_id,
                    task_variant_id=activity.task_variant_id,
                    condition_id=activity.condition_id,
                    ai_access_allowed=activity.ai_access_allowed,
                    state="not_started",
                )
            )
        self.db.commit()
        return participation
