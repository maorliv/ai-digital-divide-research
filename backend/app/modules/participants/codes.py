"""Server-side participant code generation (Spec 02, Batch 1).

The code is random, never derived from an identifier, researcher text or
personal data, and never supplied by a caller. There is no regeneration.
"""

import secrets
from collections.abc import Callable
from typing import Any

from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.modules.participants.models import Participant

MAX_ATTEMPTS = 10
CODE_CONSTRAINT = "uq_participants_code"
Randomness = Callable[[int], int]


class CodeSpaceExhausted(Exception):
    """Ten consecutive draws collided; the code space is nearly full."""


def generate_code(randbelow: Randomness = secrets.randbelow) -> str:
    return f"{randbelow(10**6):06d}"


def _is_code_collision(error: IntegrityError) -> bool:
    return getattr(error.orig, "diag", None) is not None and (
        error.orig.diag.constraint_name == CODE_CONSTRAINT
    )


def insert_with_code(
    session: Session, values: dict[str, Any], randbelow: Randomness = secrets.randbelow
) -> str | None:
    """Insert a participant row with a fresh unique code and return the code.

    Each attempt runs in a savepoint so a code violation does not abort the
    caller's transaction. A duplicate (experiment_id, creation_request_id) is
    a replay, not a collision: nothing is inserted and None is returned.
    """
    for _ in range(MAX_ATTEMPTS):
        code = generate_code(randbelow)
        stmt = (
            pg_insert(Participant)
            .values(**values, code=code)
            .on_conflict_do_nothing(index_elements=["experiment_id", "creation_request_id"])
            .returning(Participant.code)
        )
        try:
            with session.begin_nested():
                return session.execute(stmt).scalar_one_or_none()
        except IntegrityError as error:
            if not _is_code_collision(error):
                raise
    raise CodeSpaceExhausted
