import os
from pathlib import Path

from dotenv import dotenv_values

DEFAULT_TEST_URL = "postgresql+psycopg://ai_divide:change-me@localhost:5432/ai_divide_test"
BACKEND_ENV_FILE = Path(__file__).resolve().parents[1] / ".env"


def resolve_test_database_url(env_file: Path = BACKEND_ENV_FILE) -> str:
    """Process environment wins, then backend/.env, then the local default."""
    if "TEST_DATABASE_URL" in os.environ:
        return os.environ["TEST_DATABASE_URL"]
    value = dotenv_values(env_file).get("TEST_DATABASE_URL")
    return value or DEFAULT_TEST_URL
