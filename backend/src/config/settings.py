"""Typed application settings read from environment variables (deployment.md)."""

import os
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field, model_validator

DEV_ENV = "dev"
DEMO_AUTH = "demo"
_TRUE_VALUES = frozenset({"1", "true", "yes", "on"})
# src/config/settings.py -> backend/src/config -> repository root (parent of backend/)
_REPO_ROOT = Path(__file__).resolve().parents[3]


def _env(name: str, default: str) -> str:
    return os.environ.get(name, default)


def _cors_origins() -> list[str]:
    raw = _env("CORS_ORIGINS", "http://localhost:4200")
    return [origin.strip() for origin in raw.split(",") if origin.strip()]


def _log_level() -> str:
    return _env("LOG_LEVEL", "INFO").upper()


def _seed_demo_data() -> bool:
    return _env("SEED_DEMO_DATA", "false").strip().lower() in _TRUE_VALUES


def _int_env(name: str, default: int) -> int:
    return int(_env(name, str(default)))


class Settings(BaseModel):
    """Environment-driven settings. Instantiate fresh to re-read the environment."""

    model_config = ConfigDict(frozen=True)

    app_env: str = Field(default_factory=lambda: _env("APP_ENV", DEV_ENV).strip().lower())
    auth_mode: str = Field(default_factory=lambda: _env("AUTH_MODE", DEMO_AUTH).strip().lower())
    session_ttl_minutes: int = Field(
        default_factory=lambda: _int_env("SESSION_TTL_MINUTES", 480), gt=0, validate_default=True
    )
    session_idle_minutes: int = Field(
        default_factory=lambda: _int_env("SESSION_IDLE_MINUTES", 60), gt=0, validate_default=True
    )
    log_level: str = Field(default_factory=_log_level)
    cors_origins: list[str] = Field(default_factory=_cors_origins)
    seed_demo_data: bool = Field(default_factory=_seed_demo_data)
    seed_dir: str = Field(default_factory=lambda: _env("SEED_DIR", "backend/seed"))

    @model_validator(mode="after")
    def _demo_features_only_in_dev(self) -> "Settings":
        """Refuse to start with demo seeding or the passwordless stub sign-in outside dev."""
        if self.app_env == DEV_ENV:
            return self
        enabled = [
            name
            for name, on in (
                ("SEED_DEMO_DATA", self.seed_demo_data),
                (f"AUTH_MODE={DEMO_AUTH} (passwordless stub sign-in)", self.auth_mode == DEMO_AUTH),
            )
            if on
        ]
        if enabled:
            raise ValueError(
                f"APP_ENV={self.app_env!r} is not {DEV_ENV!r} but demo-only features are "
                f"enabled: {', '.join(enabled)}. Disable them or run with APP_ENV={DEV_ENV}."
            )
        return self

    @property
    def demo_auth_enabled(self) -> bool:
        return self.auth_mode == DEMO_AUTH

    def resolved_seed_dir(self) -> Path:
        """Seed directory as an absolute path; the working directory is never consulted.

        An absolute `seed_dir` is used as-is; a relative one (the default "backend/seed")
        is resolved against the repository root, found from this file's location.
        """
        path = Path(self.seed_dir)
        return path if path.is_absolute() else _REPO_ROOT / path
