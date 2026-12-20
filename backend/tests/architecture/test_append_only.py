"""E11-S3 AC4: append-only tables reject update and delete through every path (learned rule 2).

Paths per table: repository public API, ORM attribute update, ORM delete, ORM bulk
UPDATE/DELETE, raw SQL UPDATE/DELETE, INSERT OR REPLACE / REPLACE INTO, and upsert. After each
attempt the stored rows must equal the snapshot taken before.
"""

import re
from collections.abc import Callable
from dataclasses import dataclass
from decimal import Decimal
from functools import partial
from typing import Any

import pytest
from sqlalchemy import delete, text, update
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from src.repository.audit_log_repository import AuditLogRepository
from src.repository.base import AppendOnlyMixin, Base
from src.repository.decision_repository import DecisionRepository
from src.repository.models.application import ApplicationStateHistory
from src.repository.models.audit import AuditLogEntry
from src.repository.models.decision import Decision
from src.repository.models.loan import Instalment, InstalmentPayment
from src.repository.models.policy import PolicyVersionRow
from src.repository.policy_version_repository import PolicyVersionRepository
from src.repository.schedule_repository import ScheduleRepository
from src.types.errors import AppendOnlyViolationError
from tests.factories.applications import (
    NOW,
    TODAY,
    make_application,
    make_decision,
    next_id,
    seed_prerequisites,
)
from tests.factories.loans import make_scheduled_loan, pay_instalment

MUTATOR = re.compile(r"^(update|delete|remove|edit|modify|replace|set|clear|purge|save)(_|$)")
REJECTED = (AppendOnlyViolationError, DBAPIError)


@dataclass(frozen=True)
class Target:
    """One append-only table: its model and a column to tamper with (ORM value, SQL literal)."""

    table: str
    model: type[Any]
    column: str
    orm_value: Any
    sql_value: str


TARGETS = [
    Target("policy_versions", PolicyVersionRow, "change_note", "tampered", "'tampered'"),
    Target("decisions", Decision, "decided_by", "tampered", "'tampered'"),
    Target("instalments", Instalment, "emi", Decimal("1.00"), "1.00"),
    Target("audit_log", AuditLogEntry, "summary", "tampered", "'tampered'"),
    Target(
        "application_state_history", ApplicationStateHistory, "actor_id", "tampered", "'tampered'"
    ),
    Target("instalment_payments", InstalmentPayment, "interest_paid", Decimal("9.00"), "9.00"),
]
IDS = [t.table for t in TARGETS]


@pytest.fixture
def seeded(session: Session) -> Session:
    """One or more rows in every append-only table, committed."""
    seed_prerequisites(session)
    loan, instalments = make_scheduled_loan(session)
    pay_instalment(session, instalments[0], "1000.00", "7000.00")
    application = make_application(session)
    session.add(make_decision(session, application.id, "AUTO_APPROVE"))
    session.add(
        ApplicationStateHistory(
            id=next_id(session, "ASH"),
            application_id=application.id,
            from_state=None,
            to_state="SUBMITTED",
            actor_id="u-applicant-1",
            business_date=TODAY,
            changed_at=NOW,
        )
    )
    AuditLogRepository(session).add(
        AuditLogEntry(
            id=next_id(session, "AUD"),
            actor_id="u-admin",
            actor_role="ADMIN",
            action="LOAN_APPROVED",
            entity="loan",
            entity_id=loan.id,
            summary="original",
            changes=None,
            policy_version=1,
            correlation_id=None,
            business_date=TODAY,
            created_at=NOW,
        )
    )
    session.commit()
    return session


def _snapshot(session: Session, table: str) -> list[tuple[Any, ...]]:
    rows = session.execute(text(f"SELECT * FROM {table} ORDER BY rowid")).all()  # noqa: S608
    return [tuple(row) for row in rows]


def _attempt(session: Session, target: Target, action: Callable[[], object]) -> None:
    """Run `action`; it must be rejected, and the table must be unchanged afterwards."""
    before = _snapshot(session, target.table)
    assert before, f"{target.table} fixture is empty"

    def run() -> None:
        action()
        session.flush()

    with pytest.raises(REJECTED):
        run()
    session.rollback()
    assert _snapshot(session, target.table) == before


def _first(session: Session, target: Target) -> Any:
    return session.query(target.model).first()


@pytest.mark.parametrize("target", TARGETS, ids=IDS)
def test_orm_attribute_update_is_rejected(seeded: Session, target: Target) -> None:
    row = _first(seeded, target)
    _attempt(seeded, target, lambda: setattr(row, target.column, target.orm_value))


@pytest.mark.parametrize("target", TARGETS, ids=IDS)
def test_orm_delete_is_rejected(seeded: Session, target: Target) -> None:
    row = _first(seeded, target)
    _attempt(seeded, target, lambda: seeded.delete(row))


@pytest.mark.parametrize("target", TARGETS, ids=IDS)
def test_orm_bulk_update_and_delete_are_rejected(seeded: Session, target: Target) -> None:
    statement = update(target.model).values({target.column: target.orm_value})
    _attempt(seeded, target, lambda: seeded.execute(statement))
    _attempt(seeded, target, lambda: seeded.execute(delete(target.model)))


@pytest.mark.parametrize("target", TARGETS, ids=IDS)
def test_raw_sql_update_and_delete_are_rejected(seeded: Session, target: Target) -> None:
    sql_update = f"UPDATE {target.table} SET {target.column} = {target.sql_value}"
    sql_delete = f"DELETE FROM {target.table}"
    for statement in (sql_update, sql_delete, sql_update.replace("UPDATE", "UPDATE OR REPLACE")):
        _attempt(seeded, target, partial(seeded.execute, text(statement)))


@pytest.mark.parametrize("target", TARGETS, ids=IDS)
@pytest.mark.parametrize("verb", ["INSERT OR REPLACE INTO", "REPLACE INTO"])
def test_replace_on_conflict_is_rejected(seeded: Session, target: Target, verb: str) -> None:
    statement = f"{verb} {target.table} SELECT * FROM {target.table}"
    _attempt(seeded, target, lambda: seeded.execute(text(statement)))


@pytest.mark.parametrize("target", TARGETS, ids=IDS)
def test_upsert_on_conflict_is_rejected(seeded: Session, target: Target) -> None:
    pk = seeded.get_bind().dialect.name and next(
        c.name for c in Base.metadata.tables[target.table].primary_key.columns
    )
    statement = (
        f"INSERT INTO {target.table} SELECT * FROM {target.table} WHERE true "
        f"ON CONFLICT({pk}) DO UPDATE SET {target.column} = {target.sql_value}"
    )
    _attempt(seeded, target, lambda: seeded.execute(text(statement)))


def _retag(row: PolicyVersionRow) -> None:
    row.status = "ACTIVE"
    row.source = "X"


def test_policy_versions_permit_only_the_active_to_superseded_transition(seeded: Session) -> None:
    repo = PolicyVersionRepository(seeded)
    target = TARGETS[0]
    row = repo.get_active()
    _attempt(seeded, target, lambda: _retag(row))
    seeded.execute(text("UPDATE policy_versions SET status='SUPERSEDED' WHERE version=1"))
    seeded.commit()
    _attempt(
        seeded, target, lambda: seeded.execute(text("UPDATE policy_versions SET status='ACTIVE'"))
    )


@pytest.mark.parametrize(
    "repository",
    [PolicyVersionRepository, DecisionRepository, AuditLogRepository, ScheduleRepository],
)
def test_repositories_expose_no_mutating_method(repository: type[Any]) -> None:
    names = [
        n for n in dir(repository) if not n.startswith("_") and callable(getattr(repository, n))
    ]
    assert names
    assert [n for n in names if MUTATOR.match(n)] == []


def _subclasses(cls: type[Any]) -> set[type[Any]]:
    direct: list[type[Any]] = cls.__subclasses__()
    return {sub for child in direct for sub in {child, *_subclasses(child)}}


def test_every_append_only_model_is_covered_by_this_suite() -> None:
    mapped = {
        m for m in _subclasses(AppendOnlyMixin) if getattr(m, "metadata", None) is Base.metadata
    }
    tables = {str(m.__tablename__) for m in mapped}
    assert tables == {t.table for t in TARGETS}
