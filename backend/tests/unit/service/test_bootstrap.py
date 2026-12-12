"""E1-S3 AC2 'at startup' / system-design 7.4: ordered, auto-discovered startup steps."""

import logging
from collections.abc import Iterator
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest
from sqlalchemy import Engine, text
from sqlalchemy.orm import Session, sessionmaker

from src.config.settings import Settings
from src.service import bootstrap
from src.service.startup import s10_migrations


@pytest.fixture
def root_restored() -> Iterator[logging.Logger]:
    root = logging.getLogger()
    handlers, level = list(root.handlers), root.level
    yield root
    root.handlers[:] = handlers
    root.setLevel(level)


def _step(name: str, calls: list[str], *, fail: bool = False) -> ModuleType:
    def run(session: Session, settings: Settings) -> None:
        calls.append(name)
        session.execute(text(f"INSERT INTO id_sequences (prefix, next_value) VALUES ('{name}', 1)"))
        if fail:
            raise RuntimeError(f"{name} failed")

    module = ModuleType(f"src.service.startup.{name}")
    module.run = run  # type: ignore[attr-defined]
    return module


def test_real_steps_are_discovered_in_filename_order() -> None:
    names = [module.__name__ for module in bootstrap.discover_steps()]
    assert names == sorted(names)
    assert "src.service.startup.s10_migrations" in names


def test_discovery_orders_by_filename_and_ignores_other_modules(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    package = tmp_path / "fake_steps"
    package.mkdir()
    (package / "__init__.py").write_text("", encoding="utf-8")
    for name in ("s20_second", "s10_first", "helper", "s5_short"):
        (package / f"{name}.py").write_text("def run(session, settings): ...\n", encoding="utf-8")
    monkeypatch.syspath_prepend(str(tmp_path))
    names = [module.__name__ for module in bootstrap.discover_steps("fake_steps")]
    assert names == ["fake_steps.s10_first", "fake_steps.s20_second"]


def test_startup_configures_logging_then_runs_steps_in_order(
    engine: Engine, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[str] = []
    events: list[str] = []
    monkeypatch.setattr(bootstrap, "SessionLocal", sessionmaker(bind=engine))
    monkeypatch.setattr(bootstrap, "configure_logging", lambda settings: events.append("logging"))
    monkeypatch.setattr(
        bootstrap, "discover_steps", lambda: [_step("AA", calls), _step("BB", calls)]
    )
    bootstrap.startup(Settings())
    assert events == ["logging"]
    assert calls == ["AA", "BB"]
    with engine.connect() as conn:
        assert conn.execute(text("SELECT count(*) FROM id_sequences")).scalar() == 2


def test_failing_step_rolls_back_and_stops_startup(
    engine: Engine, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[str] = []
    monkeypatch.setattr(bootstrap, "SessionLocal", sessionmaker(bind=engine))
    monkeypatch.setattr(bootstrap, "configure_logging", lambda settings: None)
    monkeypatch.setattr(
        bootstrap,
        "discover_steps",
        lambda: [_step("AA", calls, fail=True), _step("BB", calls)],
    )
    with pytest.raises(RuntimeError, match="AA failed"):
        bootstrap.startup(Settings())
    assert calls == ["AA"]
    with engine.connect() as conn:
        assert conn.execute(text("SELECT count(*) FROM id_sequences")).scalar() == 0


def test_startup_defaults_settings_from_environment(
    engine: Engine, monkeypatch: pytest.MonkeyPatch
) -> None:
    seen: list[Any] = []
    monkeypatch.setattr(bootstrap, "SessionLocal", sessionmaker(bind=engine))
    monkeypatch.setattr(bootstrap, "configure_logging", seen.append)
    monkeypatch.setattr(bootstrap, "discover_steps", list)
    monkeypatch.setenv("LOG_LEVEL", "debug")
    bootstrap.startup()
    assert [settings.log_level for settings in seen] == ["DEBUG"]


def test_s10_migrations_brings_the_session_database_to_head() -> None:
    from src.repository.database import create_shared_engine

    fresh = create_shared_engine()
    with sessionmaker(bind=fresh)() as db_session:
        s10_migrations.run(db_session, Settings())
        db_session.commit()
    with fresh.connect() as conn:
        assert conn.execute(text("SELECT count(*) FROM alembic_version")).scalar() == 1
        tables = conn.execute(text("SELECT name FROM sqlite_master WHERE type='table'")).scalars()
        assert "id_sequences" in set(tables)


def test_full_startup_on_the_shared_engine_logs_json_and_migrates(
    root_restored: logging.Logger,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import json

    from src.repository import database

    monkeypatch.setenv("LOG_LEVEL", "INFO")
    bootstrap.startup()
    records = [json.loads(line) for line in capsys.readouterr().out.splitlines() if line.strip()]
    assert any(str(r["message"]).startswith("startup complete") for r in records)
    with database.engine.connect() as conn:
        assert conn.execute(text("SELECT count(*) FROM alembic_version")).scalar() == 1
