"""data-models section 1: PREFIX-NNNNNN ids allocated transactionally."""

import pytest
from sqlalchemy import Engine
from sqlalchemy.orm import Session, sessionmaker

from src.repository.database import create_shared_engine, init_database
from src.repository.ids import IdSequenceRepository


def test_ids_increment_per_prefix(session: Session) -> None:
    repo = IdSequenceRepository(session)
    assert repo.next_id("APP") == "APP-000001"
    assert repo.next_id("APP") == "APP-000002"
    assert repo.next_id("DOC") == "DOC-000001"


def test_committed_allocation_continues_in_a_new_session(engine: Engine) -> None:
    maker = sessionmaker(bind=engine)
    with maker() as first:
        IdSequenceRepository(first).next_id("APP")
        first.commit()
    with maker() as second:
        assert IdSequenceRepository(second).next_id("APP") == "APP-000002"


def test_rollback_releases_the_allocated_id(engine: Engine) -> None:
    maker = sessionmaker(bind=engine)
    with maker() as first:
        assert IdSequenceRepository(first).next_id("LN") == "LN-000001"
        first.rollback()
    with maker() as second:
        assert IdSequenceRepository(second).next_id("LN") == "LN-000001"


def test_fresh_database_restarts_at_one() -> None:
    for _ in range(2):
        fresh = create_shared_engine()
        init_database(fresh)
        with sessionmaker(bind=fresh)() as db_session:
            assert IdSequenceRepository(db_session).next_id("APP") == "APP-000001"


@pytest.mark.parametrize("prefix", ["", "app", "A", "TOOLONG", "AP1", "APP-"])
def test_invalid_prefix_is_rejected(session: Session, prefix: str) -> None:
    with pytest.raises(ValueError, match="Invalid id prefix"):
        IdSequenceRepository(session).next_id(prefix)
