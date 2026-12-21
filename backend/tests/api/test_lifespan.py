"""E1-S4 lifespan + group C carry-overs: no startup on import, engine disposed on shutdown."""

import logging
from collections.abc import Iterator
from unittest import mock

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import Engine, inspect, text

import src.main
from src.api.app import create_app, discover_routers
from src.repository import database as db


def _pragmas() -> tuple[object, object]:
    with db.engine.connect() as connection:
        return (
            connection.execute(text("PRAGMA recursive_triggers")).scalar(),
            connection.execute(text("PRAGMA foreign_keys")).scalar(),
        )


@pytest.fixture
def spy() -> Iterator[list[Engine]]:
    disposed: list[Engine] = []
    original = Engine.dispose

    def record(self: Engine, *args: object, **kwargs: object) -> None:
        disposed.append(self)
        original(self, *args, **kwargs)  # type: ignore[arg-type]

    with mock.patch.object(Engine, "dispose", record):
        yield disposed


@pytest.fixture(autouse=True)
def restored_logging() -> Iterator[None]:
    root = logging.getLogger()
    handlers, level = list(root.handlers), root.level
    yield
    root.handlers[:] = handlers
    root.setLevel(level)


def test_importing_the_entry_point_does_not_run_startup() -> None:
    assert isinstance(src.main.app, FastAPI)
    with db.engine.connect() as connection:
        assert "alembic_version" not in inspect(connection).get_table_names()


def test_startup_seeds_the_database_and_shutdown_disposes_the_engine(spy: list[Engine]) -> None:
    with TestClient(create_app()) as client:
        assert client.get("/health").json() == {"status": "ok"}
        assert not [e for e in spy if e is db.engine], "engine disposed while serving"
        with db.engine.connect() as connection:
            assert connection.execute(text("SELECT COUNT(*) FROM users")).scalar() == 6
            assert connection.execute(text("SELECT COUNT(*) FROM policy_versions")).scalar() == 1
            assert connection.execute(text("SELECT COUNT(*) FROM business_date")).scalar() == 1
        assert _pragmas() == (1, 1)
    assert [e for e in spy if e is db.engine], "shutdown must dispose the shared engine"
    assert _pragmas() == (1, 1)


def test_restart_in_the_same_process_rebuilds_cleanly(spy: list[Engine]) -> None:
    with TestClient(create_app()):
        pass
    first = len([e for e in spy if e is db.engine])
    with TestClient(create_app()) as client:
        assert client.get("/health").status_code == 200
        with db.engine.connect() as connection:
            assert connection.execute(text("SELECT COUNT(*) FROM users")).scalar() == 6
            assert connection.execute(text("SELECT COUNT(*) FROM policy_versions")).scalar() == 1
            connection.execute(
                text(
                    "INSERT INTO audit_log (id, actor_id, action, entity, entity_id, summary, "
                    "business_date, created_at) VALUES ('AUD-000001', 'system', 'EOD_RUN', "
                    "'business_date', '1', 'x', '2026-12-12', '2026-12-12 00:00:00')"
                )
            )
            with pytest.raises(Exception, match="append-only"):
                connection.execute(
                    text(
                        "INSERT OR REPLACE INTO audit_log (id, actor_id, action, entity, "
                        "entity_id, summary, business_date, created_at) "
                        "VALUES ('AUD-000001', 'system', "
                        "'EOD_RUN', 'business_date', '1', 'replaced', '2026-12-12', '2026-12-12')"
                    )
                )
            connection.rollback()
    assert len([e for e in spy if e is db.engine]) > first


def test_engine_is_disposed_even_when_the_app_body_raises(spy: list[Engine]) -> None:
    with pytest.raises(RuntimeError, match="boom"), TestClient(create_app()):
        raise RuntimeError("boom")
    assert [e for e in spy if e is db.engine]


def test_routers_are_auto_discovered() -> None:
    paths = {route.path for router in discover_routers() for route in router.routes}  # type: ignore[attr-defined]
    assert "/health" in paths


def test_uvicorn_loggers_are_routed_through_the_root_json_handler(client: TestClient) -> None:
    for name in ("uvicorn", "uvicorn.error"):
        server_logger = logging.getLogger(name)
        assert server_logger.handlers == []
        assert server_logger.propagate is True
    access = logging.getLogger("uvicorn.access")
    assert not [h for h in access.handlers if type(h) is logging.StreamHandler]
    assert access.propagate is False
    assert access.disabled is True
