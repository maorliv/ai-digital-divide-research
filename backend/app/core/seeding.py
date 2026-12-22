"""Seed and reset commands.

Usage: python -m app.core.seeding {seed|reset} [--profile minimum|full]
"""

import argparse
from collections.abc import Callable
from typing import Literal

from sqlalchemy import delete
from sqlalchemy.engine import make_url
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
LOCAL_DB_HOSTS = ("localhost", "127.0.0.1", "::1")
TEST_DB_SUFFIX = "_test"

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


def _check_reset_target(session: Session, settings: Settings) -> None:
    """Fail closed unless APP_ENV and the actual database target agree and are local."""
    env = settings.app_env
    if env not in RESET_ALLOWED_ENVS:
        raise ResetRefusedError(
            f"Reset requires APP_ENV to be explicitly set to one of "
            f"{', '.join(RESET_ALLOWED_ENVS)} (APP_ENV={env})"
        )
    bound = session.get_bind().url
    configured = make_url(settings.database_url)
    if (bound.host, bound.port, bound.database) != (
        configured.host,
        configured.port,
        configured.database,
    ):
        raise ResetRefusedError("Reset refused: session database differs from DATABASE_URL")
    if bound.host not in LOCAL_DB_HOSTS:
        raise ResetRefusedError(f"Reset refused: database host {bound.host!r} is not local")
    name = bound.database or ""
    if not name:
        raise ResetRefusedError("Reset refused: database name is missing")
    is_test_db = name.endswith(TEST_DB_SUFFIX)
    if (env == "test") != is_test_db:
        raise ResetRefusedError(
            f"Reset refused: database {name!r} is inconsistent with APP_ENV={env} "
            f"(test databases must end with {TEST_DB_SUFFIX!r}, development ones must not)"
        )


def run_reset(session: Session, settings: Settings | None = None) -> None:
    """Delete all rows from application tables. Development and test databases only."""
    from app.db_models import Base

    settings = settings or get_settings()
    _check_reset_target(session, settings)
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
