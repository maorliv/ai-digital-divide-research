"""Interfaces Runtime consumes from `participants` and `experiments`.

Design section: Injected collaborators.

The DTOs and named errors mirror the Agreed contracts `participant-entry-and-assignment.md` and
`experiment-definition-access.md`. They stand in for the providers' own `schemas.py` and
errors until those modules exist. The Minimum V1 integration checkpoint (Batch 8) replaces them
with the providers' definitions, and the contract tests then run against the real modules.
"""

from typing import Protocol, runtime_checkable

from pydantic import AwareDatetime, BaseModel, ConfigDict
from sqlalchemy.orm import Session

from app.core.ids import EntityId, EntityIdField


class _ProviderDto(BaseModel):
    model_config = ConfigDict(frozen=True)


# participant-entry-and-assignment.md


class EntryResolution(_ProviderDto):
    participant_id: EntityIdField
    credential: str
    experiment_id: EntityIdField
    assigned_path_id: EntityIdField
    definition_ref: EntityIdField
    locked: bool


class Assignment(_ProviderDto):
    experiment_id: EntityIdField
    assigned_path_id: EntityIdField
    definition_ref: EntityIdField
    locked: bool


class LockedAssignment(_ProviderDto):
    experiment_id: EntityIdField
    assigned_path_id: EntityIdField
    definition_ref: EntityIdField
    locked_at: AwareDatetime


class UnknownParticipantCode(Exception):
    """No participant has this code, or the code is malformed."""


class NoAssignment(Exception):
    """The participant exists and has no assigned path."""


class InvalidCredential(Exception):
    """The credential is not recognized."""


class ParticipantNotFound(Exception):
    """Unknown `participant_id`."""


@runtime_checkable
class ParticipantsGateway(Protocol):
    def resolve_entry(self, db: Session, participant_code: str) -> EntryResolution: ...

    def identify_participant(self, credential: str) -> EntityId: ...

    def get_assignment(self, db: Session, participant_id: EntityId) -> Assignment: ...

    # Takes no caller session: `participants` commits the lock before it returns.
    def lock_assignment(self, participant_id: EntityId) -> LockedAssignment: ...


# experiment-definition-access.md


class PathActivity(_ProviderDto):
    activity_id: EntityIdField
    position: int
    task_id: EntityIdField
    task_variant_id: EntityIdField
    condition_id: EntityIdField
    ai_access_allowed: bool


class ExecutionPath(_ProviderDto):
    experiment_id: EntityIdField
    activities: tuple[PathActivity, ...]


class TaskContent(_ProviderDto):
    """Typed content keyed by `task_type`. The field-level schema belongs to Spec 01, so the
    remaining fields pass through unchanged."""

    model_config = ConfigDict(frozen=True, extra="allow")

    task_type: str
    schema_version: int


class TaskVariantContent(_ProviderDto):
    instructions: str
    scenario: str | None = None
    content: TaskContent


class PathNotFound(Exception):
    """Unknown `path_id`."""


class DefinitionRefNotFound(Exception):
    """`definition_ref` is not recognized for the requested path or variant."""


class TaskVariantNotFound(Exception):
    """`task_variant_id` is not part of the referenced definition."""


@runtime_checkable
class ExperimentsGateway(Protocol):
    def get_execution_path(
        self, db: Session, path_id: EntityId, definition_ref: EntityId
    ) -> ExecutionPath: ...

    def get_task_variant_content(
        self, db: Session, task_variant_id: EntityId, definition_ref: EntityId
    ) -> TaskVariantContent: ...
