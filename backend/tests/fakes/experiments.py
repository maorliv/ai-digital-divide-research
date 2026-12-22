"""In-memory `experiments` provider that follows `experiment-definition-access.md`."""

from collections import Counter

from sqlalchemy.orm import Session

from app.core.ids import EntityId
from app.modules.runtime.gateways import (
    DefinitionRefNotFound,
    ExecutionPath,
    PathNotFound,
    TaskVariantContent,
    TaskVariantNotFound,
)


class FakeExperiments:
    """Definitions are immutable per `definition_ref`: every read under one reference returns
    the same data."""

    def __init__(self) -> None:
        self._paths: dict[tuple[EntityId, EntityId], ExecutionPath] = {}
        self._contents: dict[tuple[EntityId, EntityId], TaskVariantContent] = {}
        self._known_paths: set[EntityId] = set()
        self._known_refs: set[EntityId] = set()
        self.calls: Counter[str] = Counter()
        # Operation name to the exception the next calls raise, for failure injection.
        self.raise_on: dict[str, Exception] = {}

    # Setup, not part of the cross-module interface.

    def add_path(self, path_id: EntityId, definition_ref: EntityId, path: ExecutionPath) -> None:
        self._known_paths.add(path_id)
        self._known_refs.add(definition_ref)
        self._paths[(path_id, definition_ref)] = path

    def add_content(
        self, task_variant_id: EntityId, definition_ref: EntityId, content: TaskVariantContent
    ) -> None:
        self._known_refs.add(definition_ref)
        self._contents[(task_variant_id, definition_ref)] = content

    # Cross-module interface

    def get_execution_path(
        self, db: Session, path_id: EntityId, definition_ref: EntityId
    ) -> ExecutionPath:
        self._enter("get_execution_path")
        if path_id not in self._known_paths:
            raise PathNotFound
        path = self._paths.get((path_id, definition_ref))
        if path is None:
            raise DefinitionRefNotFound
        return path

    def get_task_variant_content(
        self, db: Session, task_variant_id: EntityId, definition_ref: EntityId
    ) -> TaskVariantContent:
        self._enter("get_task_variant_content")
        if definition_ref not in self._known_refs:
            raise DefinitionRefNotFound
        content = self._contents.get((task_variant_id, definition_ref))
        if content is None:
            raise TaskVariantNotFound
        return content

    def _enter(self, operation: str) -> None:
        self.calls[operation] += 1
        if operation in self.raise_on:
            raise self.raise_on[operation]
