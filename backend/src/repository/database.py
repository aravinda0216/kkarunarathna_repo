"""Shared in-memory SQLite engine, session factory and Alembic-driven initialisation."""

from collections.abc import Iterator
from pathlib import Path
from typing import Any

from alembic import command
from alembic.config import Config
from sqlalchemy import Engine, create_engine, event
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

_BACKEND_DIR = Path(__file__).resolve().parents[2]
_URL = "sqlite+pysqlite:///:memory:"


def _configure_connection(dbapi_connection: Any, _record: Any) -> None:
    """Enforce FKs and fire DELETE triggers on REPLACE conflict resolution (append-only)."""
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.execute("PRAGMA recursive_triggers=ON")
    cursor.close()


def create_shared_engine() -> Engine:
    """One StaticPool connection so every session sees the same in-memory database."""
    new_engine = create_engine(
        _URL, poolclass=StaticPool, connect_args={"check_same_thread": False}
    )
    event.listen(new_engine, "connect", _configure_connection)
    return new_engine


engine = create_shared_engine()
SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)


def init_database(target: Engine) -> None:
    """Run `alembic upgrade head` on the live connection of `target`."""
    config = Config(str(_BACKEND_DIR / "alembic.ini"))
    config.set_main_option("script_location", str(_BACKEND_DIR / "migrations"))
    with target.begin() as connection:
        config.attributes["connection"] = connection
        command.upgrade(config, "head")


def get_session() -> Iterator[Session]:
    """Request-scoped session: commit on success, roll back and re-raise on error."""
    session = SessionLocal()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
