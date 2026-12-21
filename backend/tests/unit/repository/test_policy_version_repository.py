"""E3-S2 AC2, AC3 / F060, F061: append-only policy versions, one ACTIVE."""

from datetime import datetime

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DatabaseError, IntegrityError
from sqlalchemy.orm import Session

from src.config.settings import Settings
from src.repository.models.policy import PolicyVersionRow
from src.repository.policy_seed import seed_policy_v1
from src.repository.policy_version_repository import PolicyVersionRepository
from src.types.errors import AppendOnlyViolationError, NotFoundError
from tests.factories.policy import policy_row

SEED_FILE = Settings().resolved_seed_dir() / "policy-v1.json"


@pytest.fixture
def repository(session: Session) -> PolicyVersionRepository:
    seed_policy_v1(session, SEED_FILE, datetime(2026, 12, 12, 9, 0, 0))
    session.commit()
    return PolicyVersionRepository(session)


def test_public_api_is_exactly_the_five_methods(repository: PolicyVersionRepository) -> None:
    names = sorted(
        n for n in dir(repository) if not n.startswith("_") and callable(getattr(repository, n))
    )
    assert names == ["add", "get", "get_active", "list_all", "supersede_active_and_add"]


def test_reads(repository: PolicyVersionRepository) -> None:
    assert repository.get_active().version == 1
    found = repository.get(1)
    assert found is not None
    assert found.status == "ACTIVE"
    assert repository.get(99) is None
    assert [row.version for row in repository.list_all()] == [1]


def test_get_active_without_any_active_version_is_not_found(session: Session) -> None:
    with pytest.raises(NotFoundError):
        PolicyVersionRepository(session).get_active()


@pytest.mark.parametrize(
    ("attribute", "value"),
    [
        ("document", {"schema_version": 1, "products": [], "reason_codes": [], "x": 1}),
        ("document_sha256", "0" * 64),
        ("published_by", "mallory"),
        ("published_at", datetime(2030, 1, 1)),
        ("change_note", "tampered"),
        ("source", "POLICY_MIGRATION"),
        ("schema_version", 9),
    ],
)
def test_orm_edit_of_a_stored_snapshot_raises(
    repository: PolicyVersionRepository, session: Session, attribute: str, value: object
) -> None:
    row = session.get(PolicyVersionRow, 1)
    assert row is not None
    setattr(row, attribute, value)
    with pytest.raises(AppendOnlyViolationError):
        session.flush()
    session.rollback()


def test_orm_edit_together_with_the_status_change_raises(
    repository: PolicyVersionRepository, session: Session
) -> None:
    row = session.get(PolicyVersionRow, 1)
    assert row is not None
    row.status = "SUPERSEDED"
    row.change_note = "sneaky"
    with pytest.raises(AppendOnlyViolationError):
        session.flush()
    session.rollback()


def test_orm_delete_raises(repository: PolicyVersionRepository, session: Session) -> None:
    row = session.get(PolicyVersionRow, 1)
    assert row is not None
    session.delete(row)
    with pytest.raises(AppendOnlyViolationError):
        session.flush()
    session.rollback()


@pytest.mark.parametrize(
    "statement",
    [
        "UPDATE policy_versions SET document='{}'",
        "UPDATE policy_versions SET published_by='x'",
        "UPDATE policy_versions SET status='ACTIVE', change_note='x'",
        "DELETE FROM policy_versions",
        "UPDATE policy_versions SET status='BOGUS'",
    ],
)
def test_raw_sql_mutation_aborts(
    repository: PolicyVersionRepository, session: Session, statement: str
) -> None:
    snapshot = session.execute(text("SELECT * FROM policy_versions")).all()
    with pytest.raises(DatabaseError):
        session.execute(text(statement))
    session.rollback()
    assert session.execute(text("SELECT * FROM policy_versions")).all() == snapshot


def test_only_active_to_superseded_is_a_permitted_update(
    repository: PolicyVersionRepository, session: Session
) -> None:
    row = session.get(PolicyVersionRow, 1)
    assert row is not None
    row.status = "SUPERSEDED"
    session.flush()
    row.status = "ACTIVE"
    with pytest.raises(AppendOnlyViolationError):
        session.flush()
    session.rollback()


def test_supersede_active_and_add_swaps_atomically(
    repository: PolicyVersionRepository, session: Session
) -> None:
    before = session.execute(
        text("SELECT document, document_sha256 FROM policy_versions WHERE version = 1")
    ).one()
    created = repository.supersede_active_and_add(policy_row(2, "ACTIVE"))
    session.commit()
    assert created.version == 2
    assert repository.get_active().version == 2
    superseded = repository.get(1)
    assert superseded is not None
    assert superseded.status == "SUPERSEDED"
    after = session.execute(
        text("SELECT document, document_sha256 FROM policy_versions WHERE version = 1")
    ).one()
    assert tuple(after) == tuple(before)
    assert (
        session.execute(text("SELECT COUNT(*) FROM policy_versions WHERE status='ACTIVE'")).scalar()
        == 1
    )


def test_a_failing_swap_leaves_exactly_one_active_version(
    repository: PolicyVersionRepository, session: Session
) -> None:
    with pytest.raises(IntegrityError):
        repository.supersede_active_and_add(policy_row(3, "ACTIVE", source="BOGUS"))
    session.rollback()
    assert [row.version for row in repository.list_all() if row.status == "ACTIVE"] == [1]


def test_partial_unique_index_allows_one_active_row(
    repository: PolicyVersionRepository, session: Session
) -> None:
    index_sql: str = session.execute(
        text("SELECT sql FROM sqlite_master WHERE name = 'uq_policy_versions_one_active'")
    ).scalar_one()
    assert "UNIQUE" in index_sql.upper()
    assert "status = 'ACTIVE'" in index_sql
    with pytest.raises(IntegrityError):
        repository.add(policy_row(2, "ACTIVE"))
    session.rollback()
    repository.add(policy_row(2, "SUPERSEDED"))
    repository.add(policy_row(3, "SUPERSEDED"))
    assert (
        session.execute(
            text("SELECT COUNT(*) FROM policy_versions WHERE status='SUPERSEDED'")
        ).scalar()
        == 2
    )
