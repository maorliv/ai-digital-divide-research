"""Contract-conforming fake of `experiments.service`, used until Spec 01 Batch 5 is merged.

A test double only. `FakeExperimentsService` never reads or writes any table.
"""

from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from uuid import UUID, uuid4

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.modules.experiments import errors as experiments_errors


@dataclass
class FakeIssue:
    reason_code: str
    activity_id: UUID | None = None
    position: int | None = None


@dataclass
class FakePath:
    path_id: UUID
    path_name: str
    assignable: bool = True
    issues: list[FakeIssue] = field(default_factory=list)


@dataclass
class FakePreview:
    experiment_id: UUID
    frozen: bool
    confirmation: str
    paths: list[FakePath]


class FakeExperimentsService:
    def __init__(self, preview: FakePreview | None = None, raises: Exception | None = None):
        self.preview = preview
        self.raises = raises
        self.preview_calls = 0

    def get_assignment_preview(self, db, experiment_id: UUID) -> FakePreview:
        self.preview_calls += 1
        if self.raises is not None:
            raise self.raises
        assert self.preview is not None
        return self.preview


@dataclass
class FakeCommitted:
    experiment_id: UUID
    definition_ref: UUID


class FakeCommitExperiments(FakeExperimentsService):
    """Contract-conforming `commit_assignment` on a real database, for the writer's tests.

    It performs the freeze the real Experiments commit performs, on the caller's `Session` and
    without committing, so the tests can show that the freeze and the assignment are one
    transaction. It is a test double: the application never imports it.
    """

    def __init__(self, confirmation: str = "confirm-1", reject: Exception | None = None):
        super().__init__()
        self.confirmation = confirmation
        self.reject = reject
        self.commit_calls = 0
        self.after_commit_call: Callable[[Session], None] | None = None
        self.skip_ownership_check = False

    def commit_assignment(
        self,
        db: Session,
        *,
        expected_experiment_id: UUID,
        path_id: UUID,
        confirmation: str | None,
    ) -> FakeCommitted:
        self.commit_calls += 1
        if self.reject is not None:
            raise self.reject
        owner = db.execute(
            text("SELECT experiment_id FROM execution_paths WHERE id = :p"), {"p": path_id}
        ).scalar_one_or_none()
        if owner is None:
            raise experiments_errors.PathNotFound
        if owner != expected_experiment_id and not self.skip_ownership_check:
            raise experiments_errors.PathNotInExperiment
        # The experiment row lock comes after the participant row lock held by the caller.
        row = db.execute(
            text("SELECT frozen_at, definition_ref FROM experiments WHERE id = :e FOR UPDATE"),
            {"e": owner},
        ).one()
        if row.frozen_at is None:
            if confirmation is None:
                raise experiments_errors.ConfirmationRequired
            if confirmation != self.confirmation:
                raise experiments_errors.ConfirmationStale
            reference = uuid4()
            db.execute(
                text("UPDATE experiments SET frozen_at = :t, definition_ref = :r WHERE id = :e"),
                {"t": datetime(2026, 1, 1, 12, 0, tzinfo=UTC), "r": reference, "e": owner},
            )
        else:
            if confirmation is not None and confirmation != self.confirmation:
                raise experiments_errors.ConfirmationStale
            reference = row.definition_ref
        result = FakeCommitted(owner, reference)
        if self.after_commit_call is not None:
            self.after_commit_call(db)
        return result
