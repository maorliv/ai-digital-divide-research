"""Researcher assignment writer and roster read of the participants module.

One short transaction per write (Spec 02 design, "Transaction ownership"): lock the participant
row, check the lock and the expected path, call `commit_assignment` on the same `Session`,
write the assignment and commit once. The freeze and the assignment are stored together or
not at all. Success is returned only after the commit.
"""

import logging
import re
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Literal

from sqlalchemy import select
from sqlalchemy.exc import DBAPIError, IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from app.core.clock import Clock, get_clock
from app.core.config import get_settings
from app.core.database import make_engine
from app.core.ids import EntityId, new_id
from app.modules.experiments import errors as experiments_errors
from app.modules.experiments.errors import ExperimentNotFound
from app.modules.participants.codes import insert_with_code
from app.modules.participants.credentials import issue_credential, verify_credential
from app.modules.participants.errors import (
    ASSIGNMENT_NOT_CONFIRMED,
    AssignmentChanged,
    AssignmentLocked,
    AssignmentNotConfirmed,
    AssignmentNotSaved,
    CreationNotConfirmed,
    CreationNotSaved,
    LockNotConfirmed,
    LockNotSaved,
    NoAssignment,
    ParticipantNotFound,
    RequestIdMismatch,
    UnknownParticipantCode,
    refusal_code,
)
from app.modules.participants.experiments_seam import ExperimentsService, get_experiments_service
from app.modules.participants.models import Participant
from app.modules.participants.outcomes import is_confirmed_rollback
from app.modules.participants.schemas import (
    AssignmentView,
    EntryResult,
    LockedAssignment,
    ParticipantListItem,
)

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


AssignmentOutcome = Literal["none", "assigned", "refused", "unknown"]
CREATION_FK_CONSTRAINT = "fk_participants_experiment_id_experiments"


@dataclass(frozen=True)
class AssignmentStep:
    """Outcome of the optional assignment part, kept apart from the creation outcome."""

    outcome: AssignmentOutcome
    code: str | None = None
    reason_code: str | None = None


@dataclass(frozen=True)
class CreationResult:
    """`replayed` is False only when this request inserted the row.

    `state` is an observation: what is stored now, not proof of which request wrote it.
    `assignment` is None for a replay, which never runs an assignment step.
    """

    replayed: bool
    participant_id: EntityId
    code: str
    state: ParticipantState | None
    assignment: AssignmentStep | None


def _run_creation[T](db: Session, body: Callable[[], T]) -> T:
    """Run the creation transaction and map database failures to the creation vocabulary.

    A creation that is not confirmed asserts no record and no code, and no assignment follows.
    """
    try:
        return body()
    except DBAPIError as error:
        _rollback_quietly(db)
        logger.info("creation write failed: %s", type(error.orig).__name__)
        if is_confirmed_rollback(error):
            raise CreationNotSaved from error
        raise CreationNotConfirmed from error
    except OSError as error:
        _rollback_quietly(db)
        logger.info("creation write interrupted: %s", type(error).__name__)
        raise CreationNotConfirmed from error
    except Exception:
        _rollback_quietly(db)
        raise


def _insert_or_find(
    db: Session,
    clock: Clock,
    experiment_id: EntityId,
    request_id: EntityId,
    path_id: EntityId | None,
) -> tuple[bool, ParticipantState, str]:
    """Transaction 1. Returns (replayed, state, code); a new row is committed before returning."""
    now = clock.now()
    values = {
        "id": new_id(),
        "experiment_id": experiment_id,
        "creation_request_id": request_id,
        "creation_requested_path_id": path_id,
        "created_at": now,
        "updated_at": now,
    }
    try:
        code = insert_with_code(db, values)
    except IntegrityError as error:
        if getattr(getattr(error.orig, "diag", None), "constraint_name", None) == (
            CREATION_FK_CONSTRAINT
        ):
            raise ExperimentNotFound from error
        raise
    if code is None:
        # The conflicting row is committed (the insert waits for a concurrent winner). It is
        # only read here: a replay writes nothing and never reaches Experiments.
        existing = db.execute(
            select(Participant)
            .where(
                Participant.experiment_id == experiment_id,
                Participant.creation_request_id == request_id,
            )
            .execution_options(populate_existing=True)
        ).scalar_one()
        if existing.creation_requested_path_id != path_id:
            raise RequestIdMismatch
        state = _state(existing)
        db.rollback()
        return True, state, state.code
    db.commit()
    state = ParticipantState(
        participant_id=values["id"],
        code=code,
        status="unassigned",
        assigned_path_id=None,
        created_at=now,
        assigned_at=None,
    )
    return False, state, code


def _observe(db: Session, participant_id: EntityId) -> ParticipantState | None:
    """Current stored state after a refused or unknown assignment, or None if unreadable."""
    try:
        participant = db.get(Participant, participant_id, populate_existing=True)
        state = None if participant is None else _state(participant)
        db.rollback()
        return state
    except (DBAPIError, OSError):
        _rollback_quietly(db)
        return None


def create_participant(
    db: Session,
    experiments: ExperimentsService,
    clock: Clock,
    experiment_id: EntityId,
    request_id: EntityId,
    path_id: EntityId | None = None,
    confirmation: str | None = None,
) -> CreationResult:
    """Create one participant, then optionally assign it in a second transaction.

    The creation commit is confirmed before any assignment starts and is never undone by what
    follows. A replay returns the current state and runs no assignment step.
    """
    replayed, created, code = _run_creation(
        db, lambda: _insert_or_find(db, clock, experiment_id, request_id, path_id)
    )
    if replayed:
        return CreationResult(True, created.participant_id, code, created, None)
    if path_id is None:
        return CreationResult(False, created.participant_id, code, created, AssignmentStep("none"))
    try:
        # Explicit expected null: nothing another session set after the creation is overwritten.
        state = assign_path(
            db,
            experiments,
            clock,
            created.participant_id,
            path_id,
            confirmation,
            expected_path_id=None,
        )
        return CreationResult(
            False, created.participant_id, code, state, AssignmentStep("assigned")
        )
    except AssignmentNotConfirmed:
        step = AssignmentStep("unknown", ASSIGNMENT_NOT_CONFIRMED)
    except Exception as error:
        refusal = refusal_code(error)
        if refusal is None:
            raise
        reason = error.reason if isinstance(error, experiments_errors.PathNotAssignable) else None
        step = AssignmentStep("refused", refusal, reason)
    observed = _observe(db, created.participant_id)
    return CreationResult(False, created.participant_id, code, observed, step)


def list_roster(db: Session, experiment_id: EntityId) -> list[ParticipantState]:
    rows = db.scalars(
        select(Participant)
        .where(Participant.experiment_id == experiment_id)
        .order_by(Participant.created_at, Participant.id)
    )
    return [_state(row) for row in rows]


# ---------------------------------------------------------------------------------------------
# Cross-module service interface (contract `participant-entry-and-assignment.md`).
# Every function returns DTOs from `schemas.py`, never an ORM object, and none of them logs a
# participant code, a credential or the secret.
# ---------------------------------------------------------------------------------------------

_CODE_PATTERN = re.compile(r"[0-9]{6}")
_lock_sessions: sessionmaker[Session] | None = None


def _normalize_code(raw: object) -> str:
    # ASCII digits only: `str.isdigit` would accept other scripts. Malformed and unknown codes
    # raise the same exception, so the caller cannot tell them apart.
    candidate = raw.strip() if isinstance(raw, str) else ""
    if _CODE_PATTERN.fullmatch(candidate) is None:
        raise UnknownParticipantCode
    return candidate


def _read_participant(db: Session, participant_id: EntityId) -> Participant | None:
    # populate_existing: a read reflects the stored row, not a copy cached in the identity map.
    return db.execute(
        select(Participant)
        .where(Participant.id == participant_id)
        .execution_options(populate_existing=True)
    ).scalar_one_or_none()


def resolve_entry(
    db: Session,
    participant_code: str,
    *,
    clock: Clock | None = None,
    secret: str | None = None,
) -> EntryResult:
    """Entry by code. Changes nothing: the credential is computed and no row is written."""
    code = _normalize_code(participant_code)
    participant = db.execute(
        select(Participant)
        .where(Participant.code == code)
        .execution_options(populate_existing=True)
    ).scalar_one_or_none()
    if participant is None:
        raise UnknownParticipantCode
    if participant.assigned_path_id is None or participant.definition_ref is None:
        raise NoAssignment
    credential = issue_credential(
        get_settings().participant_credential_secret if secret is None else secret,
        clock or get_clock(),
        participant.id,
    )
    return EntryResult(
        participant_id=participant.id,
        credential=credential,
        experiment_id=participant.experiment_id,
        assigned_path_id=participant.assigned_path_id,
        definition_ref=participant.definition_ref,
        locked=participant.locked_at is not None,
    )


def identify_participant(
    credential: str, *, clock: Clock | None = None, secret: str | None = None
) -> EntityId:
    """The participant id itself, as Runtime and AI Interaction expect. No session, no query."""
    return verify_credential(
        get_settings().participant_credential_secret if secret is None else secret,
        clock or get_clock(),
        credential,
    )


def get_assignment(db: Session, participant_id: EntityId) -> AssignmentView:
    participant = _read_participant(db, participant_id)
    if participant is None:
        raise ParticipantNotFound
    if participant.assigned_path_id is None or participant.definition_ref is None:
        raise NoAssignment
    return AssignmentView(
        experiment_id=participant.experiment_id,
        assigned_path_id=participant.assigned_path_id,
        definition_ref=participant.definition_ref,
        locked=participant.locked_at is not None,
    )


def _lock_session_factory() -> sessionmaker[Session]:
    global _lock_sessions
    if _lock_sessions is None:
        _lock_sessions = sessionmaker(bind=make_engine(), expire_on_commit=False)
    return _lock_sessions


def lock_assignment(
    participant_id: EntityId,
    *,
    session_factory: Callable[[], Session] | None = None,
    clock: Clock | None = None,
) -> LockedAssignment:
    """Lock the assignment in a short transaction of its own and commit before returning.

    The caller's transaction is never involved, so nothing the caller does afterwards can undo
    the lock. A repeat returns the stored values and the stored first-lock time without a write.
    The values returned are those current at the moment of the lock, after any competing
    researcher write that held the row first. If the commit outcome is unknown no values are
    returned (`LockNotConfirmed`); a retry then returns the committed lock or locks now.
    """
    factory = session_factory or _lock_session_factory()
    with factory() as session:
        try:
            participant = _lock_participant(session, participant_id)
            if participant.assigned_path_id is None or participant.definition_ref is None:
                raise NoAssignment
            if participant.locked_at is None:
                now = (clock or get_clock()).now()
                participant.locked_at = now
                participant.updated_at = now
            # Plain values, read before the commit, so the result needs no further database access.
            result = LockedAssignment(
                experiment_id=participant.experiment_id,
                assigned_path_id=participant.assigned_path_id,
                definition_ref=participant.definition_ref,
                locked_at=participant.locked_at,
            )
            session.commit()
            return result
        except DBAPIError as error:
            _rollback_quietly(session)
            logger.info("lock write failed: %s", type(error.orig).__name__)
            if is_confirmed_rollback(error):
                raise LockNotSaved from error
            raise LockNotConfirmed from error
        except OSError as error:
            _rollback_quietly(session)
            logger.info("lock write interrupted: %s", type(error).__name__)
            raise LockNotConfirmed from error


def list_participants(
    db: Session, experiment_id: EntityId, *, experiments: ExperimentsService | None = None
) -> list[ParticipantListItem]:
    """Roster for Monitoring. An unknown experiment raises `ExperimentNotFound` and a busy
    snapshot raises `ExperimentBusy`; both come from the Experiments preview and neither is
    ever turned into an empty list."""
    (experiments or get_experiments_service()).get_assignment_preview(db, experiment_id)
    rows = db.scalars(
        select(Participant)
        .where(Participant.experiment_id == experiment_id)
        .order_by(Participant.created_at, Participant.id)
        .execution_options(populate_existing=True)
    )
    return [
        ParticipantListItem(
            participant_id=row.id,
            participant_code=row.code,
            assigned_path_id=row.assigned_path_id,
            definition_ref=row.definition_ref,
        )
        for row in rows
    ]
