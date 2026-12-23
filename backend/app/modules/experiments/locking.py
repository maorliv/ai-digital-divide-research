"""Row lock on the experiment, shared by the researcher edit gateway and the assignment commit."""

import psycopg.errors
from sqlalchemy import select, text
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app.core.ids import EntityId
from app.modules.experiments.errors import ExperimentBusy
from app.modules.experiments.models import Experiment

LOCK_TIMEOUT = "5s"


def lock_experiment(
    db: Session, experiment_id: EntityId, timeout: str = LOCK_TIMEOUT
) -> Experiment | None:
    """Lock the experiment row with a bounded wait; a lock timeout raises `ExperimentBusy`.

    The caller owns the transaction, so the previous `lock_timeout` is restored afterwards
    instead of leaving the bound in force for the caller's later statements.
    """
    try:
        previous = db.execute(text("SELECT current_setting('lock_timeout')")).scalar_one()
        db.execute(text("SELECT set_config('lock_timeout', :v, true)"), {"v": timeout})
        experiment = db.execute(
            select(Experiment)
            .where(Experiment.id == experiment_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        ).scalar_one_or_none()
        db.execute(text("SELECT set_config('lock_timeout', :v, true)"), {"v": previous})
    except OperationalError as exc:
        if isinstance(exc.orig, psycopg.errors.LockNotAvailable):
            raise ExperimentBusy from None
        raise
    return experiment
