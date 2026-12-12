"""Shared in-memory SQLite engine, session factory and Alembic-driven initialisation."""

import re
import sqlite3
from collections.abc import Iterator
from pathlib import Path
from typing import Any

from alembic import command
from alembic.config import Config
from sqlalchemy import Engine, create_engine, event
from sqlalchemy.exc import DatabaseError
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


_APPEND_ONLY_TABLES = (
    "audit_log",
    "application_state_history",
    "decisions",
    "instalments",
    "instalment_payments",
)
_MUTATION = re.compile(
    rf"^\s*(?:UPDATE(?:\s+OR\s+\w+)?|DELETE\s+FROM)\s+[\"`\[]?({'|'.join(_APPEND_ONLY_TABLES)})\b",
    re.IGNORECASE,
)


def _reject_append_only_mutation(
    _connection: Any, _cursor: Any, statement: str, parameters: Any, *_rest: Any
) -> None:
    """Statement-level guard: row triggers cannot fire on an empty table, so refuse here too."""
    if _MUTATION.match(statement):
        raise DatabaseError(statement, parameters, sqlite3.IntegrityError("append-only"))


def create_shared_engine() -> Engine:
    """One StaticPool connection so every session sees the same in-memory database."""
    new_engine = create_engine(
        _URL, poolclass=StaticPool, connect_args={"check_same_thread": False}
    )
    event.listen(new_engine, "connect", _configure_connection)
    event.listen(new_engine, "before_cursor_execute", _reject_append_only_mutation)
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
