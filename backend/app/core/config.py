from functools import lru_cache
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+psycopg://ai_divide:change-me@localhost:5432/ai_divide"
    participant_credential_secret: str = ""
    # Release profile chosen at composition time; "minimum" is the safe default.
    release_scope: Literal["minimum", "full"] = "minimum"
    # Upper bound on the wait for the activity row lock when an uncertain submission outcome
    # is verified; a lock not granted in time is reported as an unknown outcome.
    submission_verification_lock_timeout_ms: int = 2000
    # Upper bound on the wait for the per-conversation chat lock; a lock not granted in time
    # is a technical failure and the client may retry (Spec 04 LD-2, LD-12).
    chat_lock_timeout_ms: int = 3000
    # Simulated latency of the scripted mock source, only to show the pending state in a demo.
    mock_response_delay_ms: int = 0
    # No default on purpose: the reset command fails closed unless APP_ENV is set
    # explicitly to "development" or "test". Normal startup does not need it.
    app_env: Literal["development", "test", "ci", "demo", "research"] | None = None


@lru_cache
def get_settings() -> Settings:
    return Settings()
