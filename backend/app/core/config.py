from functools import lru_cache
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application configuration loaded strictly from environment variables."""

    app_name: str = Field(default="AI Engineering Insights Hub API")
    app_env: str = Field(default="development")
    log_level: str = Field(default="INFO")

    # Comma-separated frontend origins allowed by CORS
    cors_origins: str = Field(default="http://localhost:5173,http://127.0.0.1:5173")

    # Supabase & PostgreSQL configuration (supplied via .env or Azure App Settings)
    supabase_url: str = Field(default="")
    supabase_anon_key: str = Field(default="")
    supabase_service_role_key: str = Field(default="")
    supabase_jwt_secret: str = Field(default="")
    database_url: str = Field(default="")

    # Database timeouts and pool bounds
    db_connect_timeout_seconds: int = Field(default=5, ge=1, le=60)
    db_statement_timeout_ms: int = Field(default=8000, ge=500, le=60000)
    db_pool_min_size: int = Field(default=1, ge=1, le=10)
    db_pool_max_size: int = Field(default=5, ge=1, le=20)

    # Default tenant UUID used when Admin triggers global ingestion
    default_organisation_id: str = Field(default="11111111-1111-1111-1111-111111111111")

    # Optional external provider API tokens (higher rate limits; never hardcoded)
    github_token: str = Field(default="")
    huggingface_token: str = Field(default="")
    stackexchange_key: str = Field(default="")

    # Explicit development-only demonstration fallback flag:
    # Only used when APP_ENV == "development" and DATABASE_URL is not set.
    enable_demo_seed_fallback: bool = Field(default=True)

    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
