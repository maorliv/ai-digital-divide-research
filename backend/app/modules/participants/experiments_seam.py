"""Call seam to the Experiments service (the only cross-module dependency of participants).

The module is resolved at call time through a FastAPI dependency, so tests substitute a
contract-conforming fake until the real `experiments.service` exists, without a code path that
bypasses the module boundary.
"""

import importlib
from typing import Any, Protocol

from sqlalchemy.orm import Session

from app.core.ids import EntityId


class ExperimentsService(Protocol):
    def get_assignment_preview(self, db: Session, experiment_id: EntityId) -> Any:
        """Contract `get_assignment_preview`; raises ExperimentNotFound or ExperimentBusy."""
        ...


def get_experiments_service() -> ExperimentsService:
    return importlib.import_module("app.modules.experiments.service")  # type: ignore[return-value]
