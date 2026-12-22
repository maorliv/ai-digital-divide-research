from tests.db_url import DEFAULT_TEST_URL, resolve_test_database_url


def test_env_var_wins_over_env_file(tmp_path, monkeypatch):
    env_file = tmp_path / ".env"
    env_file.write_text("TEST_DATABASE_URL=postgresql+psycopg://file/db\n")
    monkeypatch.setenv("TEST_DATABASE_URL", "postgresql+psycopg://env/db")
    assert resolve_test_database_url(env_file) == "postgresql+psycopg://env/db"


def test_env_file_used_when_env_var_missing(tmp_path, monkeypatch):
    env_file = tmp_path / ".env"
    env_file.write_text("TEST_DATABASE_URL=postgresql+psycopg://file/db\n")
    monkeypatch.delenv("TEST_DATABASE_URL", raising=False)
    assert resolve_test_database_url(env_file) == "postgresql+psycopg://file/db"


def test_default_when_neither_is_set(tmp_path, monkeypatch):
    monkeypatch.delenv("TEST_DATABASE_URL", raising=False)
    assert resolve_test_database_url(tmp_path / "missing.env") == DEFAULT_TEST_URL
