"""Application configuration using pydantic-settings."""

from __future__ import annotations

from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """FPL.bot configuration. Loaded from environment variables or .env file."""

    # FPL API
    fpl_api_base_url: str = "https://fantasy.premierleague.com/api"
    bootstrap_endpoint: str = "/bootstrap-static/"
    fixtures_endpoint: str = "/fixtures/"
    element_summary_endpoint: str = "/element-summary/{element_id}/"

    # Data paths
    data_dir: Path = Path("data")
    cache_dir: Path = Path(".cache")
    models_dir: Path = Path("models")

    # Optimization defaults
    default_budget: float = 100.0
    default_horizon: int = 3  # gameweeks
    solver: str = "cbc"
    solver_threads: int = 1
    solver_time_limit: int = 60  # seconds

    # Cloudflare / deployment
    cloudflare_api_token: str | None = None
    cloudflare_account_id: str | None = None
    workers_service_name: str = "fplbot-api"
    pages_project_name: str = "fplbot-dashboard"

    # ML
    ml_enabled: bool = False
    model_cache_ttl_seconds: int = 3600

    # Misc
    log_level: str = "INFO"
    debug: bool = False

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )


settings = Settings()
