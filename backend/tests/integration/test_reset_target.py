import pytest
from sqlalchemy.engine import make_url

from app.core import seeding
from app.core.config import Settings
from app.core.seeding import ResetRefusedError, run_reset
from tests.db_url import resolve_test_database_url


@pytest.fixture(autouse=True)
def _no_libpq_overrides(monkeypatch):
    for name in seeding.LIBPQ_TARGET_ENV_VARS:
        monkeypatch.delenv(name, raising=False)


def _require_allowlisted_test_url(url: str) -> None:
    if make_url(url).database != seeding.RESET_ALLOWED_DATABASES["test"]:
        pytest.skip("TEST_DATABASE_URL is not the allowlisted test database")


def test_reset_accepts_the_real_test_database(db_session, test_database_url):
    _require_allowlisted_test_url(test_database_url)
    run_reset(db_session, Settings(_env_file=None, app_env="test", database_url=test_database_url))


def test_reset_refuses_real_test_database_under_development_env(db_session):
    url = resolve_test_database_url()
    _require_allowlisted_test_url(url)
    with pytest.raises(ResetRefusedError):
        run_reset(db_session, Settings(_env_file=None, app_env="development", database_url=url))
