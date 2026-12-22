import pytest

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


@pytest.mark.parametrize("env", ["research", "demo", "ci"])
def test_reset_refuses_non_development_database(env):
    settings = Settings(_env_file=None, app_env=env)
    with pytest.raises(ResetRefusedError):
        run_reset(None, settings)
