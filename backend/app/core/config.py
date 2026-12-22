from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+psycopg://ai_divide:change-me@localhost:5432/ai_divide"
    participant_credential_secret: str = ""


@lru_cache
def get_settings() -> Settings:
    return Settings()
