"""AC-09: posting a repayment on an active loan lowers outstanding principal and re-buckets it."""

from datetime import date

import pytest
from sqlalchemy.orm import Session

from src.service.repayment_service import RepaymentService
from tests.factories.repayments import OPERATIONS, audit_actions, money, seed_active_loan

pytestmark = pytest.mark.ac("AC-09")


def test_ac09_emi_payment_lowers_principal_and_clears_the_bucket(session: Session) -> None:
    loan, _ = seed_active_loan(session, today=date(2027, 1, 20))
    loan.dpd, loan.bucket = 39, "DPD_60"
    repayment = RepaymentService(session).post(loan.id, money("8884.88"), OPERATIONS)
    assert repayment.interest_allocated == money("1000.00")
    assert repayment.principal_allocated == money("7884.88")
    assert loan.outstanding_principal == money("92115.12")
    assert (loan.dpd, loan.bucket) == (0, "CURRENT")
    assert audit_actions(session, loan.id) == ["REPAYMENT_POSTED"]


def test_ac09_partial_payment_leaves_the_loan_in_its_recalculated_bucket(session: Session) -> None:
    loan, _ = seed_active_loan(session, today=date(2027, 1, 20))
    loan.dpd, loan.bucket = 39, "DPD_60"
    RepaymentService(session).post(loan.id, money("600.00"), OPERATIONS)
    assert loan.outstanding_principal == money("100000.00")
    assert (loan.dpd, loan.bucket) == (8, "DPD_30")
