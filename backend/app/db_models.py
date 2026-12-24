"""Central model registration for Alembic.

Import each module's models here so that Base.metadata is complete. Model
definitions stay in their owning modules.
"""

from app.core.database import Base
from app.modules.ai_interaction import models as ai_interaction_models  # noqa: F401
from app.modules.experiments import models as experiments_models  # noqa: F401
from app.modules.participants import models as participants_models  # noqa: F401
from app.modules.runtime import models as runtime_models  # noqa: F401

__all__ = ["Base"]
