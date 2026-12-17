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

    # Supabase configuration (values supplied via .env or Azure App Settings)
    supabase_url: str = Field(default="")
    supabase_anon_key: str = Field(default="")
    supabase_jwt_secret: str = Field(default="")
    database_url: str = Field(default="")

    # Optional external provider API tokens (higher rate limits; never hardcoded)
    github_token: str = Field(default="")
    huggingface_token: str = Field(default="")
    stackexchange_key: str = Field(default="")

    # Explicit demonstration mode flag:
    # When true in local development without Supabase configured, serves clearly
    # labelled demo seed records and allows local role-context testing.
    enable_demo_seed_fallback: bool = Field(default=True)

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
