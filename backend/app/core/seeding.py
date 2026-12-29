"""Seed and reset commands.

Usage: python -m app.core.seeding {seed|reset} [--profile minimum|full]
"""

import argparse
import os
from collections.abc import Callable
from typing import Literal

from sqlalchemy import delete, text
from sqlalchemy.engine import URL, make_url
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
# Explicit allowlist of the only databases reset may delete from: the compose.yaml and
# CI development and test databases. Anything else, including any other local database,
# is refused.
RESET_ALLOWED_HOSTS = ("localhost", "127.0.0.1", "::1")
RESET_ALLOWED_PORT = 5432
RESET_ALLOWED_DATABASES = {"development": "ai_divide", "test": "ai_divide_test"}
# libpq environment variables that can redirect a connection away from the URL target.
LIBPQ_TARGET_ENV_VARS = (
    "PGHOST",
    "PGHOSTADDR",
    "PGPORT",
    "PGDATABASE",
    "PGSERVICE",
    "PGSERVICEFILE",
    "PGOPTIONS",
)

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


def _target(url: URL) -> tuple:
    return (url.drivername, url.username, url.host, url.port, url.database, dict(url.query))


def _check_reset_target(session: Session, settings: Settings) -> None:
    """Fail closed unless the configured and actual target is an allowlisted dev/test database."""
    env = settings.app_env
    if env not in RESET_ALLOWED_ENVS:
        raise ResetRefusedError(
            f"Reset requires APP_ENV to be explicitly set to one of "
            f"{', '.join(RESET_ALLOWED_ENVS)} (APP_ENV={env})"
        )
    expected_db = RESET_ALLOWED_DATABASES[env]
    configured = make_url(settings.database_url)
    if configured.query:
        # Query parameters such as host, hostaddr, port, dbname, service or options
        # can override the connection target that the URL appears to name.
        raise ResetRefusedError("Reset refused: DATABASE_URL must not contain query parameters")
    if not configured.drivername.startswith("postgresql"):
        raise ResetRefusedError("Reset refused: DATABASE_URL is not a PostgreSQL URL")
    if configured.host not in RESET_ALLOWED_HOSTS or configured.port != RESET_ALLOWED_PORT:
        raise ResetRefusedError("Reset refused: database host and port are not the local default")
    if configured.database != expected_db:
        raise ResetRefusedError(
            f"Reset refused: APP_ENV={env} only allows the database {expected_db!r}"
        )
    overrides = [name for name in LIBPQ_TARGET_ENV_VARS if os.environ.get(name)]
    if overrides:
        raise ResetRefusedError(
            f"Reset refused: connection target overrides are set ({', '.join(overrides)})"
        )
    if _target(session.get_bind().engine.url) != _target(configured):
        raise ResetRefusedError("Reset refused: session database differs from DATABASE_URL")
    # Confirm on the live connection which database the server actually serves.
    actual_db = session.execute(text("SELECT current_database()")).scalar_one()
    if actual_db != expected_db:
        raise ResetRefusedError(f"Reset refused: connected database is not {expected_db!r}")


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

    # Importing a module's seed file registers its seeder (one line per module with a seed).
    import app.modules.experiments.seed  # noqa: F401
    import app.modules.participants.seed  # noqa: F401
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
    # `python -m` loads this file as `__main__`, a second copy with its own empty registry, while
    # the module seeds register in `app.core.seeding`. Run the copy that has them.
    from app.core.seeding import main as registered_main

    raise SystemExit(registered_main())
