from functools import lru_cache
from typing import List

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_name: str = "Krikbuzz Live"
    environment: str = "development"
    debug: bool = False
    log_level: str = "INFO"

    # Database: PostgreSQL in prod/Docker; SQLite async fallback for local dev without Postgres
    database_url: str = "sqlite+aiosqlite:///./krikbuzz_local.db"
    db_pool_size: int = 20
    db_max_overflow: int = 20
    db_echo: bool = False

    # Redis: empty or memory:// disables external Redis and uses local in-memory pubsub/ratelimit
    redis_url: str = ""

    # Security / JWT
    jwt_secret: str = "dev-only-insecure-secret-change-me-in-production-32bytes"
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 1440

    # Admin provisioning (only provisioned when both email and password are provided)
    admin_email: str = ""
    admin_password: str = ""
    admin_name: str = "Match Admin"

    # CORS
    cors_origins: str = (
        "https://krikbuzz-live-rho-swart.vercel.app,"
        "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000"
    )

    # Gemini AI
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash"
    gemini_timeout_seconds: float = 8.0
    ai_enabled: bool = True

    # Simulator
    simulator_enabled: bool = True
    simulator_interval_seconds: float = 2.0
    simulator_match_id: str = "demo"

    # Web Push (bonus)
    vapid_public_key: str = ""
    vapid_private_key: str = ""
    vapid_claims_email: str = "mailto:admin@krikbuzz.live"

    @field_validator("database_url", mode="before")
    @classmethod
    def normalize_database_url(cls, value: str) -> str:
        if not value:
            return "sqlite+aiosqlite:///./krikbuzz_local.db"
        if value.startswith("postgres://"):
            return value.replace("postgres://", "postgresql+asyncpg://", 1)
        if value.startswith("postgresql://") and "+asyncpg" not in value:
            return value.replace("postgresql://", "postgresql+asyncpg://", 1)
        return value

    @property
    def cors_origin_list(self) -> List[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def is_postgres(self) -> bool:
        return self.database_url.startswith("postgresql")

    @property
    def has_redis(self) -> bool:
        return bool(self.redis_url and not self.redis_url.startswith("memory://"))

    @property
    def has_gemini(self) -> bool:
        return bool(self.ai_enabled and self.gemini_api_key.strip())


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
