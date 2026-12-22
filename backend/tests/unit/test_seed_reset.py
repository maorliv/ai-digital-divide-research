from types import SimpleNamespace

import pytest
from sqlalchemy.engine import make_url

from app.core import seeding
from app.core.config import Settings
from app.core.seeding import MODULE_ORDER, ResetRefusedError, register_seeder, run_reset, run_seed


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
    """Stands in for a Session; records whether any statement was executed."""

    def __init__(self, url: str):
        self._url = make_url(url)
        self.executed = 0
        self.committed = 0

    def get_bind(self):
        return SimpleNamespace(url=self._url)

    def execute(self, *_args, **_kwargs):
        self.executed += 1

    def commit(self):
        self.committed += 1


def _settings(env, url):
    return Settings(_env_file=None, app_env=env, database_url=url)


def _refused(env, settings_url, session_url=None):
    session = FakeSession(session_url or settings_url)
    with pytest.raises(ResetRefusedError):
        run_reset(session, _settings(env, settings_url))
    assert session.executed == 0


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
    "url",
    [
        "postgresql+psycopg://u:p@db.example.org:5432/ai_divide",
        "postgresql+psycopg://u:p@10.0.0.5:5432/ai_divide_test",
    ],
)
def test_reset_refuses_non_local_database_target(url):
    _refused("development" if url.endswith("divide") else "test", url)


def test_reset_refuses_inconsistent_env_and_database_name():
    _refused("development", TEST_URL)
    _refused("test", DEV_URL)


def test_reset_refuses_session_that_differs_from_configured_url():
    _refused("development", DEV_URL, session_url="postgresql+psycopg://u:p@localhost:5432/other")


@pytest.mark.parametrize(("env", "url"), [("development", DEV_URL), ("test", TEST_URL)])
def test_reset_runs_for_consistent_local_target(env, url):
    session = FakeSession(url)
    run_reset(session, _settings(env, url))
    assert session.committed == 1
