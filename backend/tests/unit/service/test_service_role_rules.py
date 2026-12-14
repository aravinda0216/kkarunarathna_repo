"""VULN-005 / review W1-W2: every operations service enforces its own role rule.

The routers already restrict roles; these tests pin the same rule one layer down, so any
future caller of the service (another route, a job) cannot bypass it, and prove that a
refused call writes nothing.
"""

from datetime import date
from decimal import Decimal

import pytest
from sqlalchemy import text
from sqlalchemy.orm import Session

from src.service.business_date_service import BusinessDateService
from src.service.clock_service import ClockService
from src.service.delinquency_service import DelinquencyService
from src.service.disbursement_service import DisbursementService
from src.service.repayment_service import RepaymentService
from src.types.enums import AuditAction, Role
from src.types.errors import ForbiddenError, NotFoundError
from src.types.identity import Actor
from tests.factories.applications import seed_prerequisites
from tests.factories.loans import make_loan
from tests.factories.repayments import APPLICANT, OPERATIONS, seed_active_loan

TABLES = ("audit_log", "disbursements", "repayments", "loans", "business_date")


def _actor(role: Role, user_id: str = "u-someone") -> Actor:
    return Actor(user_id=user_id, role=role, display_name=user_id)


def _snapshot(session: Session) -> dict[str, list[object]]:
    return {t: list(session.execute(text(f"SELECT * FROM {t}")).all()) for t in TABLES}


@pytest.mark.parametrize("role", [r for r in Role if r is not Role.OPERATIONS])
def test_disburse_requires_operations(session: Session, role: Role) -> None:
    seed_prerequisites(session)
    loan = make_loan(session, state="APPROVED")
    before = _snapshot(session)
    with pytest.raises(ForbiddenError):
        DisbursementService(session).disburse(loan.id, "NEFT-STUB", _actor(role))
    assert _snapshot(session) == before


@pytest.mark.parametrize("role", [r for r in Role if r is not Role.OPERATIONS])
def test_run_eod_requires_operations(session: Session, role: Role) -> None:
    seed_active_loan(session)
    before = _snapshot(session)
    with pytest.raises(ForbiddenError):
        DelinquencyService(session).run_eod(_actor(role))
    assert _snapshot(session) == before


@pytest.mark.parametrize("role", [Role.UNDERWRITER, Role.POLICY_MANAGER, Role.ADMIN])
def test_repayment_refuses_roles_other_than_operations_and_applicant(
    session: Session, role: Role
) -> None:
    loan, _ = seed_active_loan(session)
    before = _snapshot(session)
    with pytest.raises(ForbiddenError):
        RepaymentService(session).post(loan.id, Decimal("100.00"), _actor(role))
    assert _snapshot(session) == before


def test_repayment_on_another_applicants_loan_is_not_found(session: Session) -> None:
    loan, _ = seed_active_loan(session)
    stranger = _actor(Role.APPLICANT, "u-applicant-2")
    before = _snapshot(session)
    with pytest.raises(NotFoundError):
        RepaymentService(session).post(loan.id, Decimal("100.00"), stranger)
    assert _snapshot(session) == before


@pytest.mark.parametrize("payer", [APPLICANT, OPERATIONS])
def test_owner_and_operations_may_repay(session: Session, payer: Actor) -> None:
    loan, _ = seed_active_loan(session)
    repayment = RepaymentService(session).post(loan.id, Decimal("100.00"), payer)
    assert repayment.loan_id == loan.id


@pytest.mark.parametrize("role", [Role.OPERATIONS, Role.ADMIN])
def test_advance_moves_the_date_and_audits_it_once(session: Session, role: Role) -> None:
    seed_prerequisites(session)
    start = ClockService(session).initialise(date(2026, 12, 12))
    view = BusinessDateService(session).advance(3, _actor(role))
    rows = session.execute(
        text("SELECT action, actor_id, changes FROM audit_log WHERE action = :a"),
        {"a": AuditAction.BUSINESS_DATE_ADVANCED.value},
    ).all()
    assert (view.business_date - start).days == 3
    assert len(rows) == 1
    assert rows[0].actor_id == "u-someone"


@pytest.mark.parametrize("role", [Role.APPLICANT, Role.UNDERWRITER, Role.POLICY_MANAGER])
def test_advance_refuses_other_roles(session: Session, role: Role) -> None:
    seed_prerequisites(session)
    ClockService(session).initialise(date(2026, 12, 12))
    before = _snapshot(session)
    with pytest.raises(ForbiddenError):
        BusinessDateService(session).advance(1, _actor(role))
    assert _snapshot(session) == before
