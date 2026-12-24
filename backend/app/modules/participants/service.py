"""Researcher assignment writer and roster read of the participants module.

One short transaction per write (Spec 02 design, "Transaction ownership"): lock the participant
row, check the lock and the expected path, call `commit_assignment` on the same `Session`,
write the assignment and commit once. The freeze and the assignment are stored together or
not at all. Success is returned only after the commit.
"""

import logging
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Literal

from sqlalchemy import select
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from app.core.clock import Clock
from app.core.ids import EntityId
from app.modules.participants.errors import (
    AssignmentChanged,
    AssignmentLocked,
    AssignmentNotConfirmed,
    AssignmentNotSaved,
    ParticipantNotFound,
)
from app.modules.participants.experiments_seam import ExperimentsService
from app.modules.participants.models import Participant
from app.modules.participants.outcomes import is_confirmed_rollback

logger = logging.getLogger(__name__)

Status = Literal["unassigned", "assigned", "locked"]


class _Unset:
    """Marks an `expected_path_id` that the request did not carry (no precondition)."""

    def __repr__(self) -> str:
        return "UNSET"


UNSET = _Unset()
ExpectedPath = EntityId | None | _Unset


@dataclass(frozen=True)
class ParticipantState:
    """Plain snapshot of a participant. It deliberately carries no `locked_at`."""

    participant_id: EntityId
    code: str
    status: Status
    assigned_path_id: EntityId | None
    created_at: datetime
    assigned_at: datetime | None


def derive_status(assigned_path_id: EntityId | None, locked_at: datetime | None) -> Status:
    if locked_at is not None:
        return "locked"
    return "unassigned" if assigned_path_id is None else "assigned"


def _state(participant: Participant) -> ParticipantState:
    return ParticipantState(
        participant_id=participant.id,
        code=participant.code,
        status=derive_status(participant.assigned_path_id, participant.locked_at),
        assigned_path_id=participant.assigned_path_id,
        created_at=participant.created_at,
        assigned_at=participant.assigned_at,
    )


def _rollback_quietly(db: Session) -> None:
    try:
        db.rollback()
    except Exception:  # a dead connection cannot be rolled back; that is expected
        logger.info("rollback after a failed assignment write did not complete")


def _run_write[T](db: Session, body: Callable[[], T]) -> T:
    """Run one write transaction and map database failures to the outcome vocabulary.

    Any other exception, including every Experiments rejection, rolls back and propagates
    unchanged, so a rejection is never swallowed.
    """
    try:
        return body()
    except DBAPIError as error:
        _rollback_quietly(db)
        logger.info("assignment write failed: %s", type(error.orig).__name__)
        if is_confirmed_rollback(error):
            raise AssignmentNotSaved from error
        raise AssignmentNotConfirmed from error
    except OSError as error:
        # TimeoutError and ConnectionError are OSError. A socket-level failure raised outside the
        # driver proves nothing about the COMMIT, so it is unknown, never a rollback or a 500.
        _rollback_quietly(db)
        logger.info("assignment write interrupted: %s", type(error).__name__)
        raise AssignmentNotConfirmed from error
    except Exception:
        _rollback_quietly(db)
        raise


def _lock_participant(db: Session, participant_id: EntityId) -> Participant:
    # populate_existing: the locked row, not a copy cached in the identity map, is checked.
    participant = db.get(Participant, participant_id, with_for_update=True, populate_existing=True)
    if participant is None:
        raise ParticipantNotFound
    return participant


def _check_expected(participant: Participant, expected: ExpectedPath) -> None:
    # Runs after the lock check and after the "requested state already holds" shortcut.
    if not isinstance(expected, _Unset) and expected != participant.assigned_path_id:
        raise AssignmentChanged


def assign_path(
    db: Session,
    experiments: ExperimentsService,
    clock: Clock,
    participant_id: EntityId,
    path_id: EntityId,
    confirmation: str | None = None,
    expected_path_id: ExpectedPath = UNSET,
) -> ParticipantState:
    def body() -> ParticipantState:
        participant = _lock_participant(db, participant_id)
        if participant.locked_at is not None:
            raise AssignmentLocked
        if participant.assigned_path_id == path_id:
            # The target already holds: no write and no call to Experiments.
            state = _state(participant)
            db.rollback()
            return state
        _check_expected(participant, expected_path_id)
        committed = experiments.commit_assignment(
            db,
            expected_experiment_id=participant.experiment_id,
            path_id=path_id,
            confirmation=confirmation,
        )
        now = clock.now()
        participant.assigned_path_id = path_id
        # Only the reference returned by this commit is stored, never one from an earlier read.
        participant.definition_ref = committed.definition_ref
        participant.assigned_at = now
        participant.updated_at = now
        db.commit()
        return _state(participant)

    return _run_write(db, body)


def unassign_path(
    db: Session,
    clock: Clock,
    participant_id: EntityId,
    expected_path_id: ExpectedPath = UNSET,
) -> ParticipantState:
    """Remove the assignment before the lock. The experiment's freeze is never touched."""

    def body() -> ParticipantState:
        participant = _lock_participant(db, participant_id)
        if participant.locked_at is not None:
            raise AssignmentLocked
        if participant.assigned_path_id is None:
            state = _state(participant)
            db.rollback()
            return state
        _check_expected(participant, expected_path_id)
        now = clock.now()
        participant.assigned_path_id = None
        participant.definition_ref = None
        participant.assigned_at = None
        participant.updated_at = now
        db.commit()
        return _state(participant)

    return _run_write(db, body)


def list_roster(db: Session, experiment_id: EntityId) -> list[ParticipantState]:
    rows = db.scalars(
        select(Participant)
        .where(Participant.experiment_id == experiment_id)
        .order_by(Participant.created_at, Participant.id)
    )
    return [_state(row) for row in rows]
