"""Cross-module service functions for assignment (design, "Cross-module service interface").

Reads only: every function takes the caller's `Session`, takes no lock and never commits,
rolls back or closes it. Each result is built from one accepted snapshot of `read_definition`.
"""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.ids import EntityId
from app.modules.experiments.definition import read_definition
from app.modules.experiments.errors import PathNotFound
from app.modules.experiments.models import ExecutionPath
from app.modules.experiments.path_rules import evaluate_path, is_assignable, reason_code
from app.modules.experiments.schemas import (
    AssignabilityResult,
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
