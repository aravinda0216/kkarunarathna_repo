"""E2-S2 AC2 / F035, F036: audit_log is append-only at ORM, trigger and API level."""

import re
from datetime import date, datetime

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DatabaseError
from sqlalchemy.orm import Session

from src.repository.audit_log_repository import AuditLogRepository
from src.repository.models.audit import AuditLogEntry
from src.types.errors import AppendOnlyViolationError

NOW = datetime(2026, 12, 12, 10, 0, 0)
FORBIDDEN = re.compile(r"^(update|delete|remove|edit|modify|replace|set|clear|purge|save)(_|$)")


def _entry(number: int, **overrides: object) -> AuditLogEntry:
    values: dict[str, object] = {
        "id": f"AUD-{number:06d}",
        "actor_id": "u-admin",
        "actor_role": "ADMIN",
        "action": "LOAN_APPROVED",
        "entity": "loan",
        "entity_id": "LN-000001",
        "summary": "first",
        "changes": None,
        "policy_version": 1,
        "correlation_id": None,
        "business_date": date(2026, 12, 12),
        "created_at": NOW,
    }
    values.update(overrides)
    return AuditLogEntry(**values)


@pytest.fixture
def repository(session: Session) -> AuditLogRepository:
    repo = AuditLogRepository(session)
    repo.add(_entry(1))
    session.commit()
    return repo


def test_public_api_is_add_and_queries_only(repository: AuditLogRepository) -> None:
    names = [
        n for n in dir(repository) if not n.startswith("_") and callable(getattr(repository, n))
    ]
    assert names == ["add", "query"]
    assert not [n for n in names if FORBIDDEN.match(n)]


def test_orm_update_raises(repository: AuditLogRepository, session: Session) -> None:
    entry = session.get(AuditLogEntry, "AUD-000001")
    assert entry is not None
    entry.summary = "tampered"
    with pytest.raises(AppendOnlyViolationError):
        session.flush()
    session.rollback()


def test_orm_delete_raises(repository: AuditLogRepository, session: Session) -> None:
    entry = session.get(AuditLogEntry, "AUD-000001")
    assert entry is not None
    session.delete(entry)
    with pytest.raises(AppendOnlyViolationError):
        session.flush()
    session.rollback()


@pytest.mark.parametrize(
    "statement",
    [
        "UPDATE audit_log SET summary = 'x'",
        "DELETE FROM audit_log",
        "INSERT OR REPLACE INTO audit_log (id, actor_id, action, entity, entity_id, summary, "
        "business_date, created_at) VALUES ('AUD-000001', 'x', 'LOAN_APPROVED', 'loan', '1', "
        "'replaced', '2026-01-01', '2026-01-01T00:00:00')",
        "REPLACE INTO audit_log (id, actor_id, action, entity, entity_id, summary, "
        "business_date, created_at) VALUES ('AUD-000001', 'x', 'LOAN_APPROVED', 'loan', '1', "
        "'replaced', '2026-01-01', '2026-01-01T00:00:00')",
    ],
)
def test_raw_sql_mutation_aborts_with_the_trigger_message(
    repository: AuditLogRepository, session: Session, statement: str
) -> None:
    with pytest.raises(DatabaseError, match="append-only"):
        session.execute(text(statement))
    session.rollback()
    assert session.execute(text("SELECT summary FROM audit_log")).scalars().all() == ["first"]


def test_recursive_triggers_and_foreign_keys_are_on(session: Session) -> None:
    assert session.execute(text("PRAGMA recursive_triggers")).scalar() == 1
    assert session.execute(text("PRAGMA foreign_keys")).scalar() == 1


def test_add_returns_the_entry_and_query_orders_newest_first(
    repository: AuditLogRepository, session: Session
) -> None:
    second = repository.add(_entry(2, action="LOAN_DISBURSED", entity="application"))
    repository.add(_entry(3, actor_id="u-operations"))
    assert second.id == "AUD-000002"
    assert [e.id for e in repository.query()] == ["AUD-000003", "AUD-000002", "AUD-000001"]
    assert [e.id for e in repository.query(entity="application")] == ["AUD-000002"]
    assert [e.id for e in repository.query(actor_id="u-operations")] == ["AUD-000003"]
    assert [e.id for e in repository.query(action="LOAN_APPROVED")] == ["AUD-000003", "AUD-000001"]
    assert [e.id for e in repository.query(limit=1, offset=1)] == ["AUD-000002"]
    assert repository.query(entity="loan", actor_id="u-admin", action="LOAN_APPROVED")[0].id == (
        "AUD-000001"
    )
    assert repository.query(entity="nothing") == []


def test_query_and_count_filter_by_inclusive_business_date_range(
    repository: AuditLogRepository, session: Session
) -> None:
    from src.repository.audit_log_repository import AuditLogCounter

    counter = AuditLogCounter(session)
    for number, day in enumerate((date(2027, 1, 10), date(2027, 1, 15), date(2027, 1, 20)), 10):
        repository.add(_entry(number, business_date=day))
    repository.add(_entry(20, business_date=date(2027, 1, 15), entity="document"))
    day = date(2027, 1, 15)
    assert [e.id for e in repository.query(from_date=day, to_date=day)] == [
        "AUD-000020",
        "AUD-000011",
    ]
    assert counter.count(from_date=day, to_date=day) == 2
    assert counter.count(from_date=date(2027, 1, 15)) == 3
    assert counter.count(to_date=date(2027, 1, 14)) == 2
    assert counter.count(entity="document", from_date=day, to_date=day) == 1
    assert counter.count(from_date=date(2027, 1, 21)) == 0
    assert counter.count() == 5


def test_count_ignores_paging_and_respects_every_filter(
    repository: AuditLogRepository, session: Session
) -> None:
    from src.repository.audit_log_repository import AuditLogCounter

    counter = AuditLogCounter(session)
    repository.add(_entry(30, action="LOAN_DISBURSED", actor_id="u-operations"))
    repository.add(_entry(31, action="LOAN_APPROVED", actor_id="u-admin", entity="document"))
    assert counter.count(action="LOAN_DISBURSED") == 1
    assert counter.count(action="LOAN_APPROVED") == 2
    assert counter.count(actor_id="u-admin") == 2
    assert counter.count(actor_id="u-operations") == 1
    assert counter.count(entity="loan") == 2
    assert counter.count(entity="document") == 1
    assert len(repository.query(limit=1)) == 1
    assert counter.count() == 3
