"""Contract-conforming fake of `experiments.service`, used until Spec 01 Batch 5 is merged.

A test double only: it never reads or writes any table.
"""

from dataclasses import dataclass, field
from uuid import UUID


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
