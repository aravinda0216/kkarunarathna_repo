"""E8-S1: LoanQueryService feeds schedule progress to the domain rules (no AC of its own)."""

from datetime import date
from decimal import Decimal

import pytest
from sqlalchemy.orm import Session

from src.domain.repayment_rules import InstalmentProgress
from src.service.loan_query_service import LoanQueryService
from tests.factories.applications import seed_prerequisites
from tests.factories.loans import make_scheduled_loan, pay_instalment

ZERO = Decimal("0.00")


@pytest.fixture
def queries(session: Session) -> LoanQueryService:
    seed_prerequisites(session)
    return LoanQueryService(session)


def test_active_loans_excludes_closed_and_approved(
    queries: LoanQueryService, session: Session
) -> None:
    active_a, _ = make_scheduled_loan(session, schedule=False)
    make_scheduled_loan(session, schedule=False, state="CLOSED")
    make_scheduled_loan(session, schedule=False, state="APPROVED")
    active_b, _ = make_scheduled_loan(session, schedule=False)
    assert [loan.id for loan in queries.active_loans()] == [active_a.id, active_b.id]


def test_active_loans_is_empty_without_loans(queries: LoanQueryService) -> None:
    assert queries.active_loans() == []


def test_progress_lists_instalments_in_order_with_summed_payments(
    queries: LoanQueryService, session: Session
) -> None:
    loan, instalments = make_scheduled_loan(session, months=3, approved_on=date(2026, 12, 15))
    pay_instalment(session, instalments[0], "100.00", "200.00")
    pay_instalment(session, instalments[0], "50.00", "0.00")
    progress = queries.progress(loan.id)
    assert [p.due_date for p in progress] == [i.due_date for i in instalments]
    assert progress[0] == InstalmentProgress(
        due_date=instalments[0].due_date,
        interest=instalments[0].interest,
        principal=instalments[0].principal,
        interest_paid=Decimal("150.00"),
        principal_paid=Decimal("200.00"),
    )
    for later, instalment in zip(progress[1:], instalments[1:], strict=True):
        assert (later.interest_paid, later.principal_paid) == (ZERO, ZERO)
        assert (later.interest, later.principal) == (instalment.interest, instalment.principal)


def test_progress_of_a_loan_without_a_schedule_is_empty(
    queries: LoanQueryService, session: Session
) -> None:
    loan, _ = make_scheduled_loan(session, schedule=False)
    assert queries.progress(loan.id) == []
