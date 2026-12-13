"""Test data factories for loans, schedules and payments."""

from datetime import date
from decimal import Decimal
from typing import Any

from sqlalchemy.orm import Session

from src.repository.models import loan as loan_models
from src.repository.models.loan import Loan, Repayment
from src.repository.schedule_repository import ScheduleRepository
from src.service.emi_calculator import build_schedule, emi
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


def make_scheduled_loan(
    session: Session,
    *,
    amount: Decimal = Decimal("100000.00"),
    rate: Decimal = Decimal("12.00"),
    months: int = 12,
    approved_on: date = date(2026, 12, 15),
    due_dates: list[date] | None = None,
    schedule: bool = True,
    outstanding: Decimal | None = None,
    **overrides: Any,
) -> tuple[Loan, list[loan_models.Instalment]]:
    """A loan with its application and (by default) its repayment schedule.

    `due_dates` replaces the generated due dates one-for-one; any loan column may be given
    as an override (state, bucket, dpd, product_code, product_name, ...).
    """
    product_code = overrides.get("product_code", "PERSONAL")
    product_name = overrides.get("product_name", "Personal Loan")
    application = make_application(
        session, product_code=product_code, product_name=product_name, amount=amount
    )
    lines = build_schedule(amount, rate, months, approved_on)
    if due_dates is not None:
        lines = [
            line.model_copy(update={"due_date": due})
            for line, due in zip(lines, due_dates, strict=True)
        ]
    total_interest = sum((line.interest for line in lines), Decimal("0.00"))
    loan = make_loan(
        session,
        application.id,
        approved_amount=amount,
        annual_rate=rate,
        tenure_months=months,
        emi=emi(amount, rate, months),
        total_interest=total_interest,
        total_payable=amount + total_interest,
        outstanding_principal=amount if outstanding is None else outstanding,
        approved_on=approved_on,
        disbursed_on=None if overrides.get("state") == "APPROVED" else approved_on,
        **overrides,
    )
    instalments = ScheduleRepository(session).add_schedule(loan.id, lines) if schedule else []
    return loan, instalments


def pay_instalment(
    session: Session, instalment: loan_models.Instalment, interest: str, principal: str
) -> loan_models.InstalmentPayment:
    """Record one repayment of `interest` + `principal` against one instalment."""
    paid_interest, paid_principal = Decimal(interest), Decimal(principal)
    repayment = make_repayment(
        session,
        instalment.loan_id,
        paid_interest + paid_principal,
        interest_allocated=paid_interest,
        principal_allocated=paid_principal,
    )
    payment = loan_models.InstalmentPayment(
        id=next_id(session, "IPY"),
        instalment_id=instalment.id,
        repayment_id=repayment.id,
        interest_paid=paid_interest,
        principal_paid=paid_principal,
        created_at=NOW,
    )
    return ScheduleRepository(session).add_payment(payment)
