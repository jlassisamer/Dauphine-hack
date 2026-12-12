"""Explicit runtime configuration. Production refuses unsafe defaults."""
from __future__ import annotations
from dataclasses import dataclass
import os

@dataclass(frozen=True)
class Settings:
    environment: str = os.getenv("SANAD_ENV", "development")
    auth_secret: str = os.getenv("SANAD_AUTH_SECRET", "")
    bootstrap_token: str = os.getenv("SANAD_BOOTSTRAP_TOKEN", "")
    token_ttl_seconds: int = int(os.getenv("SANAD_TOKEN_TTL_SECONDS", "28800"))
    database_url: str = os.getenv("SANAD_DATABASE_URL", "sqlite+pysqlite:///./sanad_core.db")
    database_echo: bool = os.getenv("SANAD_DATABASE_ECHO", "false").lower() == "true"
    seed_demo_data: bool = os.getenv("SANAD_SEED_DEMO_DATA", "true").lower() == "true"
    @property
    def effective_auth_secret(self) -> str:
        if self.auth_secret: return self.auth_secret
        if self.environment == "production": raise RuntimeError("SANAD_AUTH_SECRET is required in production")
        return "development-only-secret-change-before-pilot"
    def validate(self) -> None:
        if self.environment == "production" and not self.database_url.startswith("postgresql+"):
            raise RuntimeError("SANAD_DATABASE_URL must use PostgreSQL in production")

settings = Settings()
