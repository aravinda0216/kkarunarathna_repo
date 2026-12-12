"""Typed application settings read from environment variables (deployment.md)."""

import os

from pydantic import BaseModel, ConfigDict, Field

_TRUE_VALUES = frozenset({"1", "true", "yes", "on"})


def _env(name: str, default: str) -> str:
    return os.environ.get(name, default)


def _cors_origins() -> list[str]:
    raw = _env("CORS_ORIGINS", "http://localhost:4200")
    return [origin.strip() for origin in raw.split(",") if origin.strip()]


def _log_level() -> str:
    return _env("LOG_LEVEL", "INFO").upper()


def _seed_demo_data() -> bool:
    return _env("SEED_DEMO_DATA", "true").strip().lower() in _TRUE_VALUES


class Settings(BaseModel):
    """Environment-driven settings. Instantiate fresh to re-read the environment."""

    model_config = ConfigDict(frozen=True)

    database_url: str = Field(
        default_factory=lambda: _env("DATABASE_URL", "sqlite+pysqlite:///:memory:")
    )
    log_level: str = Field(default_factory=_log_level)
    cors_origins: list[str] = Field(default_factory=_cors_origins)
    seed_demo_data: bool = Field(default_factory=_seed_demo_data)
    seed_dir: str = Field(default_factory=lambda: _env("SEED_DIR", "backend/seed"))
