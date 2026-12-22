"""Central model registration for Alembic.

Import each module's models here so that Base.metadata is complete. Model
definitions stay in their owning modules.
"""

from app.core.database import Base
from app.modules.runtime import models as runtime_models  # noqa: F401

__all__ = ["Base"]
