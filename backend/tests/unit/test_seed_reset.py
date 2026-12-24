import runpy
from types import SimpleNamespace

import pytest
from sqlalchemy.engine import make_url
from sqlalchemy.sql.dml import Delete

from app.core import seeding
from app.core.config import Settings
from app.core.seeding import MODULE_ORDER, ResetRefusedError, register_seeder, run_reset, run_seed
from app.db_models import Base


def test_seed_with_empty_registry_runs_twice(monkeypatch):
    monkeypatch.setattr(seeding, "_registry", {})
    for profile in ("minimum", "full"):
        assert run_seed(None, profile) == []
        assert run_seed(None, profile) == []


def test_seed_runs_modules_in_fixed_order(monkeypatch):
    monkeypatch.setattr(seeding, "_registry", {})
    calls = []
    for module in reversed(MODULE_ORDER):
        register_seeder(module, lambda s, p, m=module: calls.append((m, p)))
    assert run_seed(None, "full") == list(MODULE_ORDER)
    assert calls == [(m, "full") for m in MODULE_ORDER]


def test_register_rejects_unknown_module():
    with pytest.raises(ValueError):
        register_seeder("unknown", lambda s, p: None)


DEV_URL = "postgresql+psycopg://u:p@localhost:5432/ai_divide"
TEST_URL = "postgresql+psycopg://u:p@localhost:5432/ai_divide_test"


class FakeSession:
    """Stands in for a Session. Records DELETE statements and reports a server database."""

    def __init__(self, url: str, server_db: str | None = None):
        self._url = make_url(url)
        self._server_db = server_db if server_db is not None else self._url.database
        self.deletes = 0
        self.committed = 0

    def get_bind(self):
        return SimpleNamespace(engine=SimpleNamespace(url=self._url))

    def execute(self, statement, *_args, **_kwargs):
        if isinstance(statement, Delete):
            self.deletes += 1
            return None
        return SimpleNamespace(scalar_one=lambda: self._server_db)

    def commit(self):
        self.committed += 1


@pytest.fixture(autouse=True)
def _no_libpq_overrides(monkeypatch):
    for name in seeding.LIBPQ_TARGET_ENV_VARS:
        monkeypatch.delenv(name, raising=False)


def _settings(env, url):
    return Settings(_env_file=None, app_env=env, database_url=url)


def _refused(env, settings_url, session_url=None, server_db=None):
    session = FakeSession(session_url or settings_url, server_db)
    with pytest.raises(ResetRefusedError):
        run_reset(session, _settings(env, settings_url))
    assert session.deletes == 0
    assert session.committed == 0


def test_app_env_has_no_default(monkeypatch):
    monkeypatch.delenv("APP_ENV", raising=False)
    assert Settings(_env_file=None).app_env is None


def test_reset_refuses_unset_app_env(monkeypatch):
    monkeypatch.delenv("APP_ENV", raising=False)
    _refused(None, DEV_URL)


@pytest.mark.parametrize("env", ["research", "demo", "ci"])
def test_reset_refuses_non_development_environment(env):
    _refused(env, DEV_URL)


@pytest.mark.parametrize(
    ("env", "url"),
    [
        ("development", "postgresql+psycopg://u:p@db.example.org:5432/ai_divide"),
        ("test", "postgresql+psycopg://u:p@10.0.0.5:5432/ai_divide_test"),
        ("development", "postgresql+psycopg://u:p@localhost:6543/ai_divide"),
        ("development", "postgresql+psycopg://u:p@/ai_divide"),
    ],
)
def test_reset_refuses_non_default_host_or_port(env, url):
    _refused(env, url)


@pytest.mark.parametrize(
    "database", ["ai_divide_research", "research", "postgres", "ai_divide_prod"]
)
def test_reset_refuses_local_database_not_on_allowlist(database):
    _refused("development", f"postgresql+psycopg://u:p@localhost:5432/{database}")


def test_reset_refuses_inconsistent_env_and_database_name():
    _refused("development", TEST_URL)
    _refused("test", DEV_URL)


@pytest.mark.parametrize(
    "query",
    [
        "host=db.example.org",
        "hostaddr=10.0.0.5",
        "port=6543",
        "dbname=research",
        "service=research",
        "options=-csearch_path%3Dresearch",
    ],
)
def test_reset_refuses_connection_target_override_in_url(query):
    url = f"{DEV_URL}?{query}"
    _refused("development", url)


@pytest.mark.parametrize("name", ["PGHOST", "PGDATABASE", "PGSERVICE", "PGOPTIONS"])
def test_reset_refuses_libpq_environment_override(monkeypatch, name):
    monkeypatch.setenv(name, "research")
    _refused("development", DEV_URL)


def test_reset_refuses_session_that_differs_from_configured_url():
    _refused("development", DEV_URL, session_url="postgresql+psycopg://u:p@localhost:5432/other")
    _refused("development", DEV_URL, session_url=f"{DEV_URL}?host=db.example.org")


def test_reset_refuses_when_server_reports_another_database():
    _refused("development", DEV_URL, server_db="research")


@pytest.mark.parametrize(
    ("env", "url"),
    [
        ("development", DEV_URL),
        ("test", TEST_URL),
        ("test", "postgresql+psycopg://u:p@127.0.0.1:5432/ai_divide_test"),
    ],
)
def test_reset_runs_for_allowlisted_target(env, url):
    session = FakeSession(url)
    run_reset(session, _settings(env, url))
    assert session.deletes == len(Base.metadata.sorted_tables)
    assert session.committed == 1


@pytest.mark.filterwarnings("ignore:.*found in sys.modules.*:RuntimeWarning")
def test_the_command_runs_the_module_that_holds_the_registry(monkeypatch):
    # `python -m app.core.seeding` executes a second copy of the file as `__main__`. Seeders
    # register in the imported module, so the command must run that one or it seeds nothing.
    monkeypatch.setattr("app.core.seeding.main", lambda: 7)
    with pytest.raises(SystemExit) as exit_info:
        runpy.run_module("app.core.seeding", run_name="__main__")
    assert exit_info.value.code == 7
