"""Read-only snapshot helper: Monitoring's only way to open a database session.

A convention for Monitoring read requests only. It never spans a write or the assignment lock.
"""

from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import datetime
from typing import Literal

from sqlalchemy import text
from sqlalchemy.orm import Session, sessionmaker

from app.core.clock import Clock

Consistency = Literal["shared_snapshot", "per_source"]

DEFAULT_STATEMENT_TIMEOUT_MS = 10_000

# Shown with a `per_source` response (design, "Fallback if providers do not accept a session").
PER_SOURCE_NOTE = "המקורות נקראו בזמנים שונים. אם יש סתירה, אפשר לרענן"


@dataclass
class ReadSnapshot:
    # None under `per_source`: providers then run in their own transactions.
    db: Session | None
    read_marker: datetime
    consistency: Consistency
    clock: Clock
    broken: bool = False
    source_markers: dict[str, datetime] = field(default_factory=dict)

    @property
    def note(self) -> str | None:
        return PER_SOURCE_NOTE if self.consistency == "per_source" else None

    def mark_source(self, source: str) -> None:
        """Record this source's own read marker. Only meaningful under `per_source`."""
        if self.consistency == "per_source":
            self.source_markers[source] = self.clock.now()


@contextmanager
def read_snapshot(
    session_factory: Callable[[], Session] | sessionmaker[Session],
    clock: Clock,
    *,
    shared: bool = True,
    statement_timeout_ms: int = DEFAULT_STATEMENT_TIMEOUT_MS,
) -> Iterator[ReadSnapshot]:
    if not shared:
        yield ReadSnapshot(db=None, read_marker=clock.now(), consistency="per_source", clock=clock)
        return

    db = session_factory()
    try:
        # Isolation and access mode must be set before the first statement: PostgreSQL fixes
        # the snapshot at the first snapshot-taking statement and cannot change it afterwards.
        db.connection(
            execution_options={"isolation_level": "REPEATABLE READ", "postgresql_readonly": True}
        )
        # statement_timeout is not a snapshot-taking statement. int() keeps the SET literal safe.
        db.execute(text(f"SET LOCAL statement_timeout = {int(statement_timeout_ms)}"))
        yield ReadSnapshot(
            db=db, read_marker=clock.now(), consistency="shared_snapshot", clock=clock
        )
    finally:
        try:
            db.rollback()  # read-only: ends the snapshot, and is the only exit of a broken one
        finally:
            db.close()
