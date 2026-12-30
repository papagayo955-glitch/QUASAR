from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """All runtime configuration comes from the environment (prefix FI_). See .env.example."""

    model_config = SettingsConfigDict(env_prefix="FI_", env_file=".env", extra="ignore")

    database_url: str  # required, no default: credentials never live in code
    environment: str = "development"  # development | production
    allowed_origins: str = "http://localhost:3000"
    session_days: int = 14
    allow_registration: bool = True
    max_upload_bytes: int = 5_000_000
    scheduler_enabled: bool = False
    news_retention_days: int = 400

    # AI provider. The app is fully usable with ai_provider="none".
    ai_provider: str = "anthropic"  # anthropic | none
    ai_api_key: str = ""
    ai_model: str = "claude-opus-5-6"
    ai_effort: str = "medium"

    @property
    def production(self) -> bool:
        return self.environment == "production"

    @property
    def ai_configured(self) -> bool:
        return self.ai_provider == "anthropic" and bool(self.ai_api_key)

    @property
    def origins(self) -> list[str]:
        return [o.strip() for o in self.allowed_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]
