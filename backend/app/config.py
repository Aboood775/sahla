"""Application settings, loaded from environment variables and .env files."""

from functools import lru_cache
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

# Fixed at the schema level: changing it needs a migration.
EMBEDDING_DIM = 768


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
    # Also allow origins matching this regex (e.g. Vercel preview URLs).
    cors_origin_regex: str | None = None

    # Database (Supabase Postgres + pgvector)
    database_url: str = ""
    db_echo: bool = False

    # Supabase
    supabase_url: str = ""
    supabase_publishable_key: str = ""
    supabase_secret_key: str = ""
    supabase_jwt_audience: str = "authenticated"

    # Storage for uploaded knowledge files
    storage_backend: Literal["supabase", "local"] = "supabase"
    storage_bucket: str = "documents"
    local_storage_dir: str = ".storage"
    max_upload_mb: int = 10

    # Queue: "arq" = Redis + separate worker (scalable); "inline" = jobs run inside the API
    # process (single always-on instance, no Redis); "background" = jobs run after the
    # response within the same request (serverless, e.g. Vercel).
    queue_backend: Literal["arq", "inline", "background"] = "arq"
    redis_url: str = "redis://127.0.0.1:6379/0"

    # Embeddings: "gemini"/"openai" use OpenAI-compatible APIs; "fake" is offline (tests/dev)
    embeddings_provider: Literal["gemini", "openai", "fake"] = "gemini"
    embeddings_model: str = ""  # empty = provider default
    gemini_api_key: str = ""
    openai_api_key: str = ""

    # WhatsApp Cloud API (Meta). The app secret signs webhooks; tokens are per business.
    whatsapp_verify_token: str = ""
    whatsapp_app_secret: str = ""
    whatsapp_graph_url: str = "https://graph.facebook.com/v24.0"
    # Fernet key for encrypting stored access tokens (Fernet.generate_key()).
    fernet_key: str = ""
    # Per-customer inbound rate limit (abuse / LLM cost protection).
    rate_limit_messages: int = 15
    rate_limit_window_seconds: int = 300

    # Chat LLM (tool calling). Model empty = provider default.
    llm_provider: Literal["gemini", "openai"] = "gemini"
    llm_model: str = ""
    llm_fallback_model: str = "gemini-3.5-flash-lite"  # used on rate limits; empty disables
    # USD per 1M tokens, for the analytics cost estimate only (set to your model's pricing).
    llm_price_in_per_million: float = 0.30
    llm_price_out_per_million: float = 2.50

    # Agent
    agent_history_messages: int = 12  # recent messages sent verbatim
    agent_summary_trigger: int = 20  # summarize older messages once history exceeds this
    agent_max_steps: int = 6  # LLM calls per customer message (tool loops)

    # RAG
    chunk_size_chars: int = 900
    chunk_overlap_chars: int = 150

    @property
    def async_database_url(self) -> str:
        """DATABASE_URL rewritten for the asyncpg driver."""
        url = self.database_url
        for prefix in ("postgresql://", "postgres://"):
            if url.startswith(prefix):
                return "postgresql+asyncpg://" + url[len(prefix) :]
        return url

    @property
    def supabase_jwks_url(self) -> str:
        return f"{self.supabase_url.rstrip('/')}/auth/v1/.well-known/jwks.json"

    @property
    def supabase_issuer(self) -> str:
        return f"{self.supabase_url.rstrip('/')}/auth/v1"


@lru_cache
def get_settings() -> Settings:
    return Settings()
