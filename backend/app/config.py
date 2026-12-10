"""Application settings, loaded from environment variables and .env files."""

from functools import lru_cache
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Typed settings. Values come from env vars, then backend/.env, then the repo-root .env."""

    model_config = SettingsConfigDict(
        env_file=("../.env", ".env"),  # later files win
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "Sahla API"
    app_env: Literal["local", "test", "staging", "production"] = "local"
    log_level: str = "INFO"
    cors_origins: list[str] = Field(default_factory=lambda: ["http://localhost:3000"])

    # Database (Supabase Postgres + pgvector)
    database_url: str = ""

    # Supabase
    supabase_url: str = ""
    supabase_publishable_key: str = ""
    supabase_secret_key: str = ""

    # Queue
    redis_url: str = "redis://localhost:6379/0"


@lru_cache
def get_settings() -> Settings:
    return Settings()
