from functools import lru_cache
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+psycopg://ai_divide:change-me@localhost:5432/ai_divide"
    participant_credential_secret: str = ""
    # Release profile chosen at composition time; "minimum" is the safe default.
    release_scope: Literal["minimum", "full"] = "minimum"
    # The reset command only runs in "development" and "test".
    app_env: Literal["development", "test", "ci", "demo", "research"] = "development"


@lru_cache
def get_settings() -> Settings:
    return Settings()
