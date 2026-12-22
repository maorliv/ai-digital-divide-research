"""In-memory `participants` provider that follows `participant-entry-and-assignment.md`."""

import secrets
from collections import Counter
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy.orm import Session

from app.core.clock import Clock
from app.core.ids import EntityId, new_id
from app.modules.runtime.gateways import (
    Assignment,
    EntryResolution,
    InvalidCredential,
    LockedAssignment,
    NoAssignment,
    ParticipantNotFound,
    UnknownParticipantCode,
)


class AssignmentLocked(Exception):
    """Internal to `participants`: a researcher change after the lock is rejected."""


@dataclass
class _Participant:
    participant_id: EntityId
    code: str
    experiment_id: EntityId | None = None
    path_id: EntityId | None = None
    definition_ref: EntityId | None = None
    locked_at: datetime | None = None


class FakeParticipants:
    """The lock is stored as soon as `lock_assignment` returns, independent of any Runtime
    transaction, which stands for the provider's own committed transaction."""

    def __init__(self, clock: Clock) -> None:
        self._clock = clock
        self._by_id: dict[EntityId, _Participant] = {}
        self._by_code: dict[str, _Participant] = {}
        self._credentials: dict[str, EntityId] = {}
        self.calls: Counter[str] = Counter()
        # Operation name to the exception the next calls raise, for failure injection.
        self.raise_on: dict[str, Exception] = {}

    # Researcher-side setup, not part of the cross-module interface.

    def add_participant(self, code: str) -> EntityId:
        participant = _Participant(participant_id=new_id(), code=code)
        self._by_id[participant.participant_id] = participant
        self._by_code[code] = participant
        return participant.participant_id

    def assign(
        self,
        participant_id: EntityId,
        experiment_id: EntityId,
        path_id: EntityId,
        definition_ref: EntityId,
    ) -> None:
        participant = self._by_id[participant_id]
        if participant.locked_at is not None:
            raise AssignmentLocked
        participant.experiment_id = experiment_id
        participant.path_id = path_id
        participant.definition_ref = definition_ref

    def unassign(self, participant_id: EntityId) -> None:
        participant = self._by_id[participant_id]
        if participant.locked_at is not None:
            raise AssignmentLocked
        participant.experiment_id = participant.path_id = participant.definition_ref = None

    # Cross-module interface

    def resolve_entry(self, db: Session, participant_code: str) -> EntryResolution:
        self._enter("resolve_entry")
        participant = self._by_code.get(participant_code)
        if participant is None:
            raise UnknownParticipantCode
        experiment_id, path_id, definition_ref = self._assigned(participant)
        credential = secrets.token_urlsafe(16)
        self._credentials[credential] = participant.participant_id
        return EntryResolution(
            participant_id=participant.participant_id,
            credential=credential,
            experiment_id=experiment_id,
            assigned_path_id=path_id,
            definition_ref=definition_ref,
            locked=participant.locked_at is not None,
        )

    def identify_participant(self, credential: str) -> EntityId:
        self._enter("identify_participant")
        participant_id = self._credentials.get(credential)
        if participant_id is None:
            raise InvalidCredential
        return participant_id

    def get_assignment(self, db: Session, participant_id: EntityId) -> Assignment:
        self._enter("get_assignment")
        participant = self._find(participant_id)
        experiment_id, path_id, definition_ref = self._assigned(participant)
        return Assignment(
            experiment_id=experiment_id,
            assigned_path_id=path_id,
            definition_ref=definition_ref,
            locked=participant.locked_at is not None,
        )

    def lock_assignment(self, participant_id: EntityId) -> LockedAssignment:
        self._enter("lock_assignment")
        participant = self._find(participant_id)
        experiment_id, path_id, definition_ref = self._assigned(participant)
        if participant.locked_at is None:
            participant.locked_at = self._clock.now()
        return LockedAssignment(
            experiment_id=experiment_id,
            assigned_path_id=path_id,
            definition_ref=definition_ref,
            locked_at=participant.locked_at,
        )

    def _enter(self, operation: str) -> None:
        self.calls[operation] += 1
        if operation in self.raise_on:
            raise self.raise_on[operation]

    def _find(self, participant_id: EntityId) -> _Participant:
        participant = self._by_id.get(participant_id)
        if participant is None:
            raise ParticipantNotFound
        return participant

    @staticmethod
    def _assigned(participant: _Participant) -> tuple[EntityId, EntityId, EntityId]:
        if participant.path_id is None:
            raise NoAssignment
        assert participant.experiment_id is not None and participant.definition_ref is not None
        return participant.experiment_id, participant.path_id, participant.definition_ref
