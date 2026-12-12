"""Shared pytest fixtures: a fresh, fully migrated in-memory database per test."""

from collections.abc import Iterator

import pytest
from sqlalchemy import Engine
from sqlalchemy.orm import Session, sessionmaker

from src.repository.database import create_shared_engine, init_database


@pytest.fixture
def engine() -> Iterator[Engine]:
    """Fresh shared-connection engine migrated to head through init_database."""
    fresh = create_shared_engine()
    init_database(fresh)
    yield fresh
    fresh.dispose()


@pytest.fixture
def session(engine: Engine) -> Iterator[Session]:
    with sessionmaker(bind=engine, expire_on_commit=False)() as db_session:
        yield db_session
