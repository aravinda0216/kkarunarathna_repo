from pathlib import Path

import pytest

from src.config import constants, context
from src.config.settings import Settings

ENV_NAMES = (
    "LOG_LEVEL",
    "CORS_ORIGINS",
    "SEED_DEMO_DATA",
    "SEED_DIR",
    "APP_ENV",
    "AUTH_MODE",
    "SESSION_TTL_MINUTES",
    "SESSION_IDLE_MINUTES",
)


@pytest.fixture(autouse=True)
def clean_env(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in ENV_NAMES:
        monkeypatch.delenv(name, raising=False)


def test_defaults() -> None:
    s = Settings()
    assert s.log_level == "INFO"
    assert s.cors_origins == ["http://localhost:4200"]
    assert s.seed_demo_data is False
    assert (s.app_env, s.auth_mode) == ("dev", "demo")
    assert (s.session_ttl_minutes, s.session_idle_minutes) == (480, 60)
    assert s.seed_dir == "backend/seed"


def test_environment_overrides_are_read_on_each_instantiation(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("LOG_LEVEL", "debug")
    monkeypatch.setenv("CORS_ORIGINS", "http://a:1, http://b:2")
    monkeypatch.setenv("SEED_DEMO_DATA", "true")
    monkeypatch.setenv("SEED_DIR", "/app/seed")
    monkeypatch.setenv("SESSION_TTL_MINUTES", "30")
    monkeypatch.setenv("SESSION_IDLE_MINUTES", "5")
    s = Settings()
    assert s.log_level == "DEBUG"
    assert s.cors_origins == ["http://a:1", "http://b:2"]
    assert s.seed_demo_data is True
    assert s.seed_dir == "/app/seed"
    assert (s.session_ttl_minutes, s.session_idle_minutes) == (30, 5)
    monkeypatch.setenv("LOG_LEVEL", "WARNING")
    assert Settings().log_level == "WARNING"


def test_explicit_arguments_win_over_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LOG_LEVEL", "DEBUG")
    assert Settings(log_level="ERROR").log_level == "ERROR"


def test_context_correlation_id_round_trip() -> None:
    assert context.get_correlation_id() is None
    token = context.set_correlation_id("abc")
    assert context.get_correlation_id() == "abc"
    context.correlation_id_var.reset(token)
    assert context.get_correlation_id() is None


def test_constants() -> None:
    assert "APP" in constants.ID_PREFIXES
    assert "application/pdf" in constants.ALLOWED_UPLOAD_CONTENT_TYPES
    assert constants.DEFAULT_PAGE_LIMIT <= constants.MAX_PAGE_LIMIT


def test_default_seed_dir_resolves_against_the_repository_root(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    expected = Path(__file__).resolve().parents[4] / "backend" / "seed"
    assert Settings().seed_dir == "backend/seed"
    for cwd in (tmp_path, expected.parent, expected.parent.parent):
        monkeypatch.chdir(cwd)
        resolved = Settings().resolved_seed_dir()
        assert resolved == expected
        assert (resolved / "users.json").is_file()


def test_absolute_seed_dir_is_used_as_is(tmp_path: Path) -> None:
    assert Settings(seed_dir=str(tmp_path)).resolved_seed_dir() == tmp_path


def test_relative_seed_dir_override_is_also_resolved_against_the_repository_root() -> None:
    root = Path(__file__).resolve().parents[4]
    assert Settings(seed_dir="elsewhere/seed").resolved_seed_dir() == root / "elsewhere" / "seed"


def test_demo_features_are_refused_outside_dev(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("APP_ENV", "production")
    with pytest.raises(ValueError, match="AUTH_MODE=demo"):
        Settings()
    monkeypatch.setenv("AUTH_MODE", "disabled")
    assert Settings().demo_auth_enabled is False
    monkeypatch.setenv("SEED_DEMO_DATA", "true")
    with pytest.raises(ValueError, match="SEED_DEMO_DATA"):
        Settings()


def test_non_dev_with_demo_features_off_starts(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("APP_ENV", "Staging")
    monkeypatch.setenv("AUTH_MODE", "disabled")
    assert Settings().app_env == "staging"


def test_non_positive_session_lifetimes_are_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SESSION_IDLE_MINUTES", "0")
    with pytest.raises(ValueError, match="greater than 0"):
        Settings()


def test_app_refuses_to_start_with_demo_seed_outside_dev(monkeypatch: pytest.MonkeyPatch) -> None:
    from src.api.app import create_app

    monkeypatch.setenv("APP_ENV", "production")
    with pytest.raises(ValueError, match="demo-only features"):
        create_app()
