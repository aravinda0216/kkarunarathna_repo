"""E1-S3 AC1, AC2, AC4 (F011, F012, F015): shared engine, init_database, get_session."""

import inspect as pyinspect
import logging
import threading
from collections.abc import Generator
from typing import cast

import pytest
from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import Engine, text
from sqlalchemy import inspect as sa_inspect
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from src.repository import database
from src.repository.database import create_shared_engine, get_session, init_database


def _sessions() -> Generator[Session, None, None]:
    """get_session() is declared as an Iterator (FastAPI dependency); it is a generator."""
    return cast(Generator[Session, None, None], get_session())


def test_module_engine_is_static_pool_in_memory_sqlite() -> None:
    assert isinstance(database.engine.pool, StaticPool)
    assert database.engine.url.get_backend_name() == "sqlite"
    assert database.engine.url.database in (None, "", ":memory:")


def test_session_local_is_bound_to_the_shared_engine() -> None:
    with database.SessionLocal() as db_session:
        assert db_session.get_bind() is database.engine


def test_sessions_and_threads_see_the_same_database(engine: Engine) -> None:
    maker = sessionmaker(bind=engine)
    with maker() as first:
        first.execute(text("INSERT INTO id_sequences (prefix, next_value) VALUES ('ZZ', 1)"))
        first.commit()
    with maker() as second:
        assert second.execute(text("SELECT prefix FROM id_sequences")).scalars().all() == ["ZZ"]
    seen: list[object] = []

    def worker() -> None:
        with maker() as third:
            seen.append(third.execute(text("SELECT prefix FROM id_sequences")).scalar())

    thread = threading.Thread(target=worker)
    thread.start()
    thread.join()
    assert seen == ["ZZ"]


def test_foreign_keys_are_enforced(engine: Engine) -> None:
    with engine.connect() as conn:
        assert conn.execute(text("PRAGMA foreign_keys")).scalar() == 1


def test_fresh_shared_engine_connection_has_both_pragmas_on() -> None:
    with create_shared_engine().connect() as conn:
        assert conn.execute(text("PRAGMA foreign_keys")).scalar() == 1
        assert conn.execute(text("PRAGMA recursive_triggers")).scalar() == 1


def test_init_database_reaches_the_script_head() -> None:
    fresh = create_shared_engine()
    assert "alembic_version" not in sa_inspect(fresh).get_table_names()
    init_database(fresh)
    config = Config(str(database._BACKEND_DIR / "alembic.ini"))
    config.set_main_option("script_location", str(database._BACKEND_DIR / "migrations"))
    heads = ScriptDirectory.from_config(config).get_heads()
    with fresh.connect() as conn:
        versions = [row[0] for row in conn.execute(text("SELECT version_num FROM alembic_version"))]
    assert len(heads) == 1
    assert versions == heads


def test_init_database_is_idempotent(engine: Engine) -> None:
    init_database(engine)
    with engine.connect() as conn:
        assert conn.execute(text("SELECT count(*) FROM alembic_version")).scalar() == 1


def test_migrations_leave_application_logging_alone(
    caplog: pytest.LogCaptureFixture,
) -> None:
    root = logging.getLogger()
    handlers = list(root.handlers)
    before = {name for name, lg in logging.root.manager.loggerDict.items() if _disabled(lg)}
    init_database(create_shared_engine())
    assert root.handlers == handlers
    assert {name for name, lg in logging.root.manager.loggerDict.items() if _disabled(lg)} == before


def _disabled(candidate: object) -> bool:
    return isinstance(candidate, logging.Logger) and candidate.disabled


def test_get_session_is_a_plain_generator_function() -> None:
    assert pyinspect.isgeneratorfunction(get_session)


def test_get_session_commits_on_success(engine: Engine, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(database, "SessionLocal", sessionmaker(bind=engine))
    gen = _sessions()
    db_session = next(gen)
    assert isinstance(db_session, Session)
    db_session.execute(text("INSERT INTO id_sequences (prefix, next_value) VALUES ('OK', 1)"))
    with pytest.raises(StopIteration):
        next(gen)
    with sessionmaker(bind=engine)() as check:
        assert check.execute(text("SELECT count(*) FROM id_sequences")).scalar() == 1


def test_get_session_rolls_back_and_reraises(
    engine: Engine, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(database, "SessionLocal", sessionmaker(bind=engine))
    gen = _sessions()
    db_session = next(gen)
    db_session.execute(text("INSERT INTO id_sequences (prefix, next_value) VALUES ('NO', 1)"))
    with pytest.raises(RuntimeError, match="boom"):
        gen.throw(RuntimeError("boom"))
    with sessionmaker(bind=engine)() as check:
        assert check.execute(text("SELECT count(*) FROM id_sequences")).scalar() == 0


def test_each_call_yields_a_distinct_session(
    engine: Engine, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(database, "SessionLocal", sessionmaker(bind=engine))
    first, second = _sessions(), _sessions()
    assert next(first) is not next(second)
    first.close()
    second.close()


@pytest.mark.parametrize(
    "table",
    ["audit_log", "application_state_history", "decisions", "instalments", "instalment_payments"],
)
@pytest.mark.parametrize(
    "verb", ["UPDATE {t} SET id = id", "delete from {t}", "UPDATE OR REPLACE {t} SET id = id"]
)
def test_mutation_of_an_append_only_table_is_refused_even_when_it_is_empty(
    table: str, verb: str
) -> None:
    from sqlalchemy import text
    from sqlalchemy.exc import DatabaseError

    from src.repository import database

    test_engine = database.create_shared_engine()
    database.init_database(test_engine)
    with test_engine.connect() as connection, pytest.raises(DatabaseError, match="append-only"):
        connection.execute(text(verb.format(t=table)))
    test_engine.dispose()


def test_other_statements_are_not_refused() -> None:
    from sqlalchemy import text

    from src.repository import database

    test_engine = database.create_shared_engine()
    database.init_database(test_engine)
    with test_engine.begin() as connection:
        connection.execute(text("UPDATE users SET display_name = display_name"))
        connection.execute(text("SELECT * FROM audit_log"))
    test_engine.dispose()
