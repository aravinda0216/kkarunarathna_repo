"""Test data factories for loans, schedules and payments."""

from datetime import date
from decimal import Decimal
from typing import Any

from sqlalchemy.orm import Session

from src.repository.models.loan import Loan, Repayment
from tests.factories.applications import NOW, TODAY, make_application, next_id


def make_loan(session: Session, application_id: str | None = None, **overrides: Any) -> Loan:
    values: dict[str, Any] = {
        "id": next_id(session, "LN"),
        "application_id": application_id or make_application(session).id,
        "applicant_id": "u-applicant-1",
        "product_code": "PERSONAL",
        "product_name": "Personal Loan",
        "policy_version": 1,
        "approved_amount": Decimal("300000.00"),
        "annual_rate": Decimal("13.50"),
        "tenure_months": 24,
        "emi": Decimal("14333.10"),
        "total_interest": Decimal("43994.40"),
        "total_payable": Decimal("343994.40"),
        "outstanding_principal": Decimal("300000.00"),
        "outstanding_interest": Decimal("0.00"),
        "dpd": 0,
        "bucket": "CURRENT",
        "state": "ACTIVE",
        "approved_on": date(2026, 5, 26),
        "disbursed_on": None,
        "closed_on": None,
        "created_at": NOW,
        "updated_at": NOW,
    }
    values.update(overrides)
    loan = Loan(**values)
    session.add(loan)
    session.flush()
    return loan


def make_repayment(session: Session, loan_id: str, amount: Decimal, **overrides: Any) -> Repayment:
    values: dict[str, Any] = {
        "id": next_id(session, "RPY"),
        "loan_id": loan_id,
        "amount": amount,
        "interest_allocated": Decimal("0.00"),
        "principal_allocated": amount,
        "excess_to_principal": Decimal("0.00"),
        "posted_by": "u-operations",
        "posted_by_role": "OPERATIONS",
        "business_date": TODAY,
        "posted_at": NOW,
    }
    values.update(overrides)
    repayment = Repayment(**values)
    session.add(repayment)
    session.flush()
    return repayment
