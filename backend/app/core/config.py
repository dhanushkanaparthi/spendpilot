from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import List
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# Project root is two levels above backend/app/core/config.py
PROJECT_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_ENV_FILE = PROJECT_ROOT / ".env"


def normalize_database_url(raw_url: str) -> str:
    """Normalize PostgreSQL URL to psycopg v3 driver and enforce SSL for remote hosts."""
    url = raw_url.strip()
    if url.startswith("postgres://"):
        url = "postgresql+psycopg://" + url[len("postgres://") :]
    elif url.startswith("postgresql://"):
        url = "postgresql+psycopg://" + url[len("postgresql://") :]

    parsed = urlparse(url)
    if parsed.scheme.startswith("postgresql"):
        query = dict(parse_qsl(parsed.query, keep_blank_values=True))
        host = (parsed.hostname or "").lower()
        is_local = host in {"localhost", "127.0.0.1", "::1"}
        if not is_local and "sslmode" not in query:
            query["sslmode"] = "require"
        parsed = parsed._replace(query=urlencode(query))
        url = urlunparse(parsed)
    return url


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(DEFAULT_ENV_FILE) if DEFAULT_ENV_FILE.exists() else ".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    APP_NAME: str = "SpendPilot"
    APP_ENV: str = "development"
    APP_BASE_URL: str = "http://localhost:8000"
    CORS_ORIGINS: str = "http://localhost:5173,http://localhost:8000"
    DEFAULT_CURRENCY: str = "INR"

    DATABASE_URL: str

    JWT_SECRET_KEY: str
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRE_MINUTES: int = 1440

    MCP_AUTH_MODE: str = "bearer"
    MCP_BEARER_TOKEN: str = ""
    MCP_PUBLIC_URL: str = ""
    MCP_ALLOWED_HOSTS: str = ""

    # Optional seed demo account variables (never hardcoded passwords)
    SEED_DEMO_ADMIN_EMAIL: str = "admin@spendpilot.demo"
    SEED_DEMO_ADMIN_PASSWORD: str = ""
    SEED_DEMO_MANAGER_EMAIL: str = "manager@spendpilot.demo"
    SEED_DEMO_MANAGER_PASSWORD: str = ""
    SEED_DEMO_REQUESTER_EMAIL: str = "requester@spendpilot.demo"
    SEED_DEMO_REQUESTER_PASSWORD: str = ""

    # Optional override used only by isolated pytest runs
    TEST_DATABASE_SCHEMA: str = ""

    @field_validator("DATABASE_URL")
    @classmethod
    def _validate_db_url(cls, v: str) -> str:
        if not v or not v.strip():
            raise ValueError("DATABASE_URL must be configured")
        normalized = normalize_database_url(v)
        if not normalized.startswith("postgresql+psycopg://"):
            raise ValueError("DATABASE_URL must be a PostgreSQL connection string")
        return normalized

    @field_validator("JWT_SECRET_KEY")
    @classmethod
    def _validate_jwt_secret(cls, v: str) -> str:
        if not v or len(v.strip()) < 24 or "REPLACE_WITH" in v:
            raise ValueError("JWT_SECRET_KEY must be a strong secret (at least 24 chars)")
        return v.strip()

    @field_validator("DEFAULT_CURRENCY")
    @classmethod
    def _validate_default_currency(cls, v: str) -> str:
        code = v.strip().upper()
        if len(code) != 3 or not code.isalpha():
            raise ValueError("DEFAULT_CURRENCY must be a 3-letter ISO-4217 code")
        return code

    @property
    def cors_origin_list(self) -> List[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]

    @property
    def mcp_allowed_hosts(self) -> List[str]:
        """Explicit Host allowlist for MCP DNS rebinding protection."""
        hosts: set[str] = {"localhost", "localhost:*", "127.0.0.1", "127.0.0.1:*"}
        for raw_url in (self.APP_BASE_URL, self.MCP_PUBLIC_URL):
            if raw_url and raw_url.strip():
                parsed = urlparse(raw_url.strip())
                if parsed.hostname:
                    hosts.add(parsed.hostname.lower())
                    hosts.add(f"{parsed.hostname.lower()}:*")
        if self.MCP_ALLOWED_HOSTS and self.MCP_ALLOWED_HOSTS.strip():
            for entry in self.MCP_ALLOWED_HOSTS.split(","):
                cleaned = entry.strip().lower()
                if cleaned:
                    hosts.add(cleaned)
        return sorted(hosts)

    def sanitized_db_target(self) -> str:
        """Return safe host/db summary with NO credentials."""
        parsed = urlparse(self.DATABASE_URL)
        return f"{parsed.hostname or 'unknown'}:{parsed.port or 5432}/{parsed.path.lstrip('/')}"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
