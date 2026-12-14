"""Fixtures for repayment-posting tests: an ACTIVE scheduled loan on a chosen business date."""

from datetime import date
from decimal import Decimal
from typing import Any

from sqlalchemy import text
from sqlalchemy.orm import Session

from src.repository.models.loan import Instalment, Loan
from src.service.clock_service import ClockService
from src.types.enums import Role
from src.types.identity import Actor
from tests.factories.applications import seed_prerequisites
from tests.factories.loans import make_scheduled_loan

OPERATIONS = Actor(user_id="u-operations", role=Role.OPERATIONS, display_name="Meera Iyer")
APPLICANT = Actor(user_id="u-applicant-1", role=Role.APPLICANT, display_name="Asha Rao")
APPROVED_ON = date(2026, 12, 12)
FIRST_DUE = date(2027, 1, 12)


def seed_active_loan(
    session: Session, today: date = FIRST_DUE, **options: Any
) -> tuple[Loan, list[Instalment]]:
    """The 100000.00 / 12% / 12 loan (first instalment due 2027-01-12) with the clock on `today`."""
    seed_prerequisites(session)
    ClockService(session).initialise(today)
    options.setdefault("approved_on", APPROVED_ON)
    loan, instalments = make_scheduled_loan(session, state="ACTIVE", **options)
    session.execute(
        text("UPDATE applications SET state = 'ACTIVE' WHERE id = :id"), {"id": loan.application_id}
    )
    session.flush()
    session.expire_all()
    return loan, instalments


def audit_actions(session: Session, entity_id: str) -> list[str]:
    rows = session.execute(
        text("SELECT action FROM audit_log WHERE entity_id = :i ORDER BY id"), {"i": entity_id}
    )
    return [str(row[0]) for row in rows]


def money(value: str) -> Decimal:
    return Decimal(value)
