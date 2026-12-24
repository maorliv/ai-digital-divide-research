"""Cross-module service functions for assignment (design, "Cross-module service interface").

Every function takes the caller's `Session` and never commits, rolls back or closes it. The
preview and the check only read, take no lock, and build each result from one accepted
snapshot of `read_definition`. `commit_assignment` is the only write: it freezes inside the
caller's transaction, and nothing in this module unfreezes.
"""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.clock import Clock, SystemClock
from app.core.ids import EntityId, new_id
from app.modules.experiments.definition import read_definition, read_definition_locked
from app.modules.experiments.errors import (
    ConfirmationRequired,
    ConfirmationStale,
    ExperimentNotFound,
    PathNotAssignable,
    PathNotFound,
    PathNotInExperiment,
)
from app.modules.experiments.locking import lock_experiment
from app.modules.experiments.models import ExecutionPath
from app.modules.experiments.path_rules import evaluate_path, is_assignable, reason_code
from app.modules.experiments.schemas import (
    AssignabilityResult,
    AssignmentCommitResult,
    AssignmentPathPreview,
    AssignmentPreview,
    PathIssueOut,
)


def get_assignment_preview(db: Session, experiment_id: EntityId) -> AssignmentPreview:
    snapshot = read_definition(db, experiment_id)
    rules = snapshot.rules_snapshot()
    paths = []
    for path in snapshot.paths:
        issues = evaluate_path(rules, path.id)
        paths.append(
            AssignmentPathPreview(
                path_id=path.id,
                path_name=path.name,
                assignable=is_assignable(issues),
                issues=[
                    PathIssueOut(code=i.code, activity_id=i.activity_id, position=i.position)
                    for i in issues
                ],
            )
        )
    return AssignmentPreview(
        experiment_id=snapshot.experiment_id,
        frozen=snapshot.frozen,
        confirmation=snapshot.confirmation,
        paths=paths,
    )


def check_path_assignable(db: Session, path_id: EntityId) -> AssignabilityResult:
    """Evaluate the current stored path; works on a frozen experiment and issues no reference."""
    row = db.execute(
        select(ExecutionPath.id, ExecutionPath.experiment_id).where(ExecutionPath.id == path_id)
    ).one_or_none()
    if row is None:
        raise PathNotFound
    path_id, experiment_id = row
    snapshot = read_definition(db, experiment_id)
    code = reason_code(evaluate_path(snapshot.rules_snapshot(), path_id))
    if code is not None:
        return AssignabilityResult(assignable=False, reason_code=code)
    return AssignabilityResult(assignable=True, experiment_id=experiment_id)


def commit_assignment(
    db: Session,
    *,
    expected_experiment_id: EntityId,
    path_id: EntityId,
    confirmation: str | None,
    clock: Clock | None = None,
) -> AssignmentCommitResult:
    """Freeze the experiment inside the caller's transaction and return its reference.

    Checks run in the contract's order and stop at the first failure. A rejection writes
    nothing. The row lock is held until the caller commits or rolls back, so the freeze and
    the caller's assignment write persist together or not at all.
    """
    owner = db.execute(
        select(ExecutionPath.experiment_id).where(ExecutionPath.id == path_id)
    ).scalar_one_or_none()
    if owner is None:
        raise PathNotFound
    if owner != expected_experiment_id:
        raise PathNotInExperiment
    experiment = lock_experiment(db, owner)
    if experiment is None:
        raise ExperimentNotFound
    snapshot = read_definition_locked(db, owner)
    if path_id not in {p.id for p in snapshot.paths}:
        raise PathNotFound
    code = reason_code(evaluate_path(snapshot.rules_snapshot(), path_id))
    if code is not None:
        raise PathNotAssignable(code)
    if experiment.frozen_at is None:
        if confirmation is None:
            raise ConfirmationRequired
        if confirmation != snapshot.confirmation:
            raise ConfirmationStale
        experiment.frozen_at = (clock or SystemClock()).now()
        experiment.definition_ref = new_id()
        db.flush()
    elif confirmation is not None and confirmation != snapshot.confirmation:
        raise ConfirmationStale
    assert experiment.definition_ref is not None
    return AssignmentCommitResult(experiment_id=owner, definition_ref=experiment.definition_ref)
