"""Seed and reset commands.

Usage: python -m app.core.seeding {seed|reset} [--profile minimum|full]
"""

import argparse
from collections.abc import Callable
from typing import Literal

from sqlalchemy import delete
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings

Profile = Literal["minimum", "full"]
PROFILES: tuple[Profile, ...] = ("minimum", "full")

# Fixed order: later modules may reference rows created by earlier ones.
MODULE_ORDER: tuple[str, ...] = (
    "experiments",
    "participants",
    "runtime",
    "ai_interaction",
    "monitoring",
)
RESET_ALLOWED_ENVS = ("development", "test")

Seeder = Callable[[Session, Profile], None]
_registry: dict[str, Seeder] = {}


class ResetRefusedError(RuntimeError):
    pass


def register_seeder(module: str, seeder: Seeder) -> None:
    if module not in MODULE_ORDER:
        raise ValueError(f"Unknown seed module: {module}")
    _registry[module] = seeder


def run_seed(session: Session, profile: Profile) -> list[str]:
    """Run registered seeders in the fixed module order; returns the modules that ran."""
    ran = []
    for module in MODULE_ORDER:
        seeder = _registry.get(module)
        if seeder is not None:
            seeder(session, profile)
            ran.append(module)
    return ran


def run_reset(session: Session, settings: Settings | None = None) -> None:
    """Delete all rows from application tables. Development and test databases only."""
    from app.db_models import Base

    settings = settings or get_settings()
    if settings.app_env not in RESET_ALLOWED_ENVS:
        raise ResetRefusedError(
            f"Reset is limited to {', '.join(RESET_ALLOWED_ENVS)} databases "
            f"(APP_ENV={settings.app_env})"
        )
    for table in reversed(Base.metadata.sorted_tables):
        session.execute(delete(table))
    session.commit()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m app.core.seeding")
    parser.add_argument("command", choices=("seed", "reset"))
    parser.add_argument("--profile", choices=PROFILES, default=None)
    args = parser.parse_args(argv)

    from app.core.database import get_session

    session = next(get_session())
    try:
        if args.command == "reset":
            run_reset(session)
        else:
            profile = args.profile or get_settings().release_scope
            run_seed(session, profile)
            session.commit()
    except ResetRefusedError as exc:
        print(str(exc))
        return 1
    finally:
        session.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
