"""Synthetic participants of the Minimum V1 profile.

Runs after the Experiments seed and builds every participant through the service functions, so
the invariants hold. Request identifiers and demonstration codes are fixed. A rerun finds each
participant again as a replay and does nothing else, so an assignment set later is never
overwritten. Assigning freezes the seed experiment, which is why it is never extended.
Codes are drawn by the service; only this seed makes it draw the fixed demonstration codes.
Fictional participants only: no real person or personal data. The Full V1 set is Task 9.4.
"""

import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from unittest import mock

from sqlalchemy.orm import Session, sessionmaker

from app.core.clock import SystemClock
from app.core.ids import EntityId
from app.core.seeding import Profile, register_seeder
from app.modules.participants import codes, service
from app.modules.participants.experiments_seam import get_experiments_service

# The Minimum seed experiment of the Experiments seed. Participants may not import that module,
# so the reserved identifier is repeated here; a test compares the two.
SEED_EXPERIMENT_ID: EntityId = uuid.UUID("12c07482-e6ea-57e4-b138-f9023df2b994")

# Reserved for the Minimum profile. Changing it changes every seeded request identifier.
_NAMESPACE = uuid.UUID("0b7a5e2c-8f4d-4c61-b0a9-5d2e7c13f6a4")


@dataclass(frozen=True)
class SeedParticipant:
    label: str
    code: str
    path_index: int | None  # index into the experiment's paths ordered by identifier
    locked: bool = False

    @property
    def request_id(self) -> EntityId:
        return uuid.uuid5(_NAMESPACE, f"minimum:{self.label}")


# One unassigned, two assigned on different paths, one locked.
MINIMUM_PARTICIPANTS = (
    SeedParticipant("unassigned", "100001", None),
    SeedParticipant("assigned-a", "100002", 0),
    SeedParticipant("assigned-b", "100003", 1),
    SeedParticipant("locked", "100004", 0, locked=True),
)


@contextmanager
def _fixed_code(code: str) -> Iterator[None]:
    """Make the service insert `code`. A taken code fails after the usual attempts."""

    def insert(session: Session, values: dict) -> str | None:
        return codes.insert_with_code(session, values, randbelow=lambda _: int(code))

    with mock.patch.object(service, "insert_with_code", insert):
        yield


def seed_participants(db: Session, profile: Profile) -> None:
    if profile != "minimum":
        return
    experiments = get_experiments_service()
    clock = SystemClock()
    preview = experiments.get_assignment_preview(db, SEED_EXPERIMENT_ID)
    path_ids = sorted(path.path_id for path in preview.paths)
    for entry in MINIMUM_PARTICIPANTS:
        path_id = None if entry.path_index is None else path_ids[entry.path_index]
        # The confirmation is read again for each participant: the first assignment freezes.
        confirmation = experiments.get_assignment_preview(db, SEED_EXPERIMENT_ID).confirmation
        with _fixed_code(entry.code):
            result = service.create_participant(
                db,
                experiments,
                clock,
                SEED_EXPERIMENT_ID,
                entry.request_id,
                path_id,
                confirmation,
            )
        if result.replayed:
            continue
        if path_id is not None and (
            result.assignment is None or result.assignment.outcome != "assigned"
        ):
            raise RuntimeError(f"Seed participant {entry.label!r} was not assigned")
        if entry.locked:
            # Own transaction, as Runtime calls it; the assignment is already committed.
            service.lock_assignment(
                result.participant_id,
                session_factory=sessionmaker(bind=db.get_bind(), expire_on_commit=False),
                clock=clock,
            )


register_seeder("participants", seed_participants)
