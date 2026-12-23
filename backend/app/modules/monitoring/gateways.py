"""One typed gateway per provider operation, each returning an explicit read outcome.

The provider functions and their named exception classes are injected through `ProviderOp`
bindings, so this module imports no provider code. Only the exception classes a contract
lists are caught. Any other exception is a defect and propagates (12.9).
"""

import logging
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, Literal

from sqlalchemy.exc import DBAPIError, SQLAlchemyError

from app.modules.monitoring.assumptions import Capability, ContractProfile
from app.modules.monitoring.snapshot import ReadSnapshot

logger = logging.getLogger(__name__)

FailureCause = Literal["provider_error", "not_supported", "snapshot_aborted", "partial"]


@dataclass(frozen=True)
class Ok[T]:
    value: T


@dataclass(frozen=True)
class NotFound:
    kind: str  # named provider error, for example "PathNotFound"


@dataclass(frozen=True)
class Failed:
    cause: FailureCause


type ReadOutcome[T] = Ok[T] | NotFound | Failed


@dataclass(frozen=True)
class ProviderOp:
    """A provider service function plus the named errors its contract lists for it."""

    source: str
    call: Callable[..., Any]
    not_found: tuple[type[Exception], ...] = ()
    # Named read errors that mean "the read failed technically" (for example ExperimentBusy or
    # InteractionStoreError). SQLAlchemyError is always technical.
    technical: tuple[type[Exception], ...] = ()


@dataclass(frozen=True)
class Providers:
    list_participants: ProviderOp
    get_definition_labels: ProviderOp
    get_execution_path: ProviderOp
    list_submissions: ProviderOp
    get_progress: ProviderOp
    list_interactions: ProviderOp


def is_connection_lost(err: Exception) -> bool:
    return isinstance(err, DBAPIError) and bool(err.connection_invalidated)


def _guarded(snap: ReadSnapshot, op: ProviderOp, *args: Any, **kwargs: Any) -> ReadOutcome[Any]:
    if snap.broken:
        return Failed("snapshot_aborted")
    technical = (SQLAlchemyError, *op.technical)
    try:
        if snap.db is None:
            # per_source: the provider runs in its own transaction with its own marker.
            snap.mark_source(op.source)
            result = op.call(*args, **kwargs)
        else:
            # A savepoint keeps a failing statement from poisoning the snapshot.
            with snap.db.begin_nested():
                result = op.call(snap.db, *args, **kwargs)
    except op.not_found as err:
        _log(op, "not_found", err)
        return NotFound(type(err).__name__)
    except technical as err:
        _log(op, "failed", err)
        # Only a shared session can be poisoned by a lost connection. Per-source providers
        # own independent transactions, so one failed source must not suppress the others.
        if snap.db is not None and is_connection_lost(err):
            snap.broken = True
        return Failed("provider_error")
    if getattr(result, "is_partial", False):
        # Incomplete coverage is stated, never presented as a complete (or empty) result.
        _log(op, "partial", None)
        return Failed("partial")
    return Ok(result)


def _log(op: ProviderOp, outcome: str, err: Exception | None) -> None:
    # Class name only: a database message can echo research text (13.3).
    logger.warning(
        "monitoring read source=%s outcome=%s error=%s",
        op.source,
        outcome,
        type(err).__name__ if err else "-",
    )


def list_participants(
    snap: ReadSnapshot, providers: Providers, experiment_id: Any
) -> ReadOutcome[Any]:
    return _guarded(snap, providers.list_participants, experiment_id)


def get_definition_labels(
    snap: ReadSnapshot, providers: Providers, request: Any, definition_ref: Any
) -> ReadOutcome[Any]:
    return _guarded(snap, providers.get_definition_labels, request, definition_ref)


def get_execution_path(
    snap: ReadSnapshot,
    providers: Providers,
    profile: ContractProfile,
    path_id: Any,
    definition_ref: Any,
) -> ReadOutcome[Any]:
    if not profile.has(Capability.PLAN_ACCESS):
        return Failed("not_supported")
    return _guarded(snap, providers.get_execution_path, path_id, definition_ref)


def list_submissions(
    snap: ReadSnapshot, providers: Providers, experiment_id: Any, participant_id: Any = None
) -> ReadOutcome[Any]:
    return _guarded(snap, providers.list_submissions, experiment_id, participant_id)


def get_progress(snap: ReadSnapshot, providers: Providers, participant_id: Any) -> ReadOutcome[Any]:
    return _guarded(snap, providers.get_progress, participant_id)


def list_interactions(
    snap: ReadSnapshot, providers: Providers, participant_id: Any, activity_id: Any = None
) -> ReadOutcome[Any]:
    return _guarded(snap, providers.list_interactions, participant_id, activity_id)
