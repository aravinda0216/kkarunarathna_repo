"""E7-S3 AC3-AC4 (F155, F156): the loan's terms and its schedule anchored on the business date."""

from datetime import date
from decimal import Decimal

import pytest
from sqlalchemy.orm import Session

from src.domain.repayment_rules import add_months, build_schedule, emi
from src.repository.schedule_repository import ScheduleRepository
from src.service.clock_service import ClockService
from src.service.loan_service import LoanService
from src.types.enums import Bucket, LoanState
from tests.factories.approval import make_docs_verified, publish_rate, seed_products
from tests.factories.documents import BUSINESS_DATE, UNDERWRITER, seed_world

PERSONAL = next(product for product in seed_products() if product["code"] == "PERSONAL")
PINNED_RATE = Decimal(PERSONAL["annual_rate"])


@pytest.fixture
def db(session: Session) -> Session:
    seed_world(session)
    return session


@pytest.fixture
def service(db: Session) -> LoanService:
    return LoanService(db)


# ---- AC3: the loan's terms ----------------------------------------------------------------


def test_ac3_loan_terms_come_from_the_application_and_pinned_product(
    db: Session, service: LoanService
) -> None:
    application = make_docs_verified(db, amount=Decimal("300000.00"), tenure_months=24)
    loan = service.approve(application.id, UNDERWRITER)
    assert loan.id.startswith("LN-")
    assert (loan.applicant_id, loan.product_code, loan.product_name) == (
        application.applicant_id,
        "PERSONAL",
        PERSONAL["name"],
    )
    assert loan.approved_amount == Decimal("300000.00")
    assert loan.annual_rate == PINNED_RATE
    assert (loan.tenure_months, loan.policy_version) == (24, application.policy_version)
    assert loan.emi == emi(Decimal("300000.00"), PINNED_RATE, 24)
    assert loan.outstanding_principal == loan.approved_amount
    assert loan.outstanding_interest == Decimal("0.00")
    assert (loan.state, loan.bucket, loan.dpd) == (LoanState.APPROVED.value, Bucket.CURRENT, 0)
    assert (loan.approved_on, loan.disbursed_on, loan.closed_on) == (BUSINESS_DATE, None, None)


def test_ac3_totals_reconcile_with_the_stored_schedule(db: Session, service: LoanService) -> None:
    application = make_docs_verified(db, amount=Decimal("100000.00"), tenure_months=12)
    loan = service.approve(application.id, UNDERWRITER)
    rows = ScheduleRepository(db).list_instalments(loan.id)
    assert loan.total_interest == sum(row.interest for row in rows)
    assert loan.total_payable == loan.approved_amount + loan.total_interest
    assert loan.total_payable == sum(row.principal + row.interest for row in rows)


def test_ac3_rate_comes_from_the_pinned_version_not_the_active_one(
    db: Session, service: LoanService
) -> None:
    application = make_docs_verified(db)
    newer_rate = PINNED_RATE - Decimal("1.50")
    newer = publish_rate(db, "PERSONAL", newer_rate)
    assert newer != application.policy_version
    loan = service.approve(application.id, UNDERWRITER)
    assert loan.annual_rate == PINNED_RATE
    assert loan.policy_version == application.policy_version
    assert loan.emi == emi(application.amount, PINNED_RATE, application.tenure_months)


def test_ac3_application_under_the_newer_version_gets_the_newer_rate(
    db: Session, service: LoanService
) -> None:
    newer_rate = PINNED_RATE + Decimal("1.25")
    newer = publish_rate(db, "PERSONAL", newer_rate)
    application = make_docs_verified(db, policy_version=newer)
    assert service.approve(application.id, UNDERWRITER).annual_rate == newer_rate


# ---- AC4: schedule generated at approval, anchored on the business date -------------------


def test_ac4_schedule_is_anchored_on_the_current_business_date(
    db: Session, service: LoanService
) -> None:
    advanced_to = ClockService(db).advance(40)
    application = make_docs_verified(db, amount=Decimal("100000.00"), tenure_months=12)
    loan = service.approve(application.id, UNDERWRITER)
    rows = ScheduleRepository(db).list_instalments(loan.id)
    assert loan.approved_on == advanced_to
    assert [row.instalment_no for row in rows] == list(range(1, 13))
    assert [row.due_date for row in rows] == [add_months(advanced_to, n) for n in range(1, 13)]
    assert sum(row.principal for row in rows) == loan.approved_amount
    assert rows[-1].closing_balance == Decimal("0.00")


def test_ac4_stored_schedule_matches_the_calculator(db: Session, service: LoanService) -> None:
    application = make_docs_verified(db, amount=Decimal("100000.00"), tenure_months=12)
    loan = service.approve(application.id, UNDERWRITER)
    stored = [
        (r.instalment_no, r.due_date, r.opening_balance, r.emi, r.principal, r.interest)
        for r in ScheduleRepository(db).list_instalments(loan.id)
    ]
    expected = [
        (
            line.instalment_no,
            line.due_date,
            line.opening_balance,
            line.emi,
            line.principal,
            line.interest,
        )
        for line in build_schedule(Decimal("100000.00"), PINNED_RATE, 12, BUSINESS_DATE)
    ]
    assert stored == expected
    assert all(r.emi == loan.emi for r in ScheduleRepository(db).list_instalments(loan.id)[:-1])


def test_ac4_month_end_business_date_clamps_due_dates(session: Session) -> None:
    seed_world(session)
    ClockService(session).initialise(date(2027, 1, 31))
    application = make_docs_verified(session, amount=Decimal("120000.00"), tenure_months=12)
    loan = LoanService(session).approve(application.id, UNDERWRITER)
    dues = [row.due_date for row in ScheduleRepository(session).list_instalments(loan.id)]
    assert dues[:3] == [date(2027, 2, 28), date(2027, 3, 31), date(2027, 4, 30)]
    assert dues[-1] == date(2028, 1, 31)


def test_ac4_business_date_far_from_the_wall_clock_is_the_anchor(session: Session) -> None:
    seed_world(session)
    ClockService(session).initialise(date(2031, 7, 10))
    application = make_docs_verified(session, amount=Decimal("100000.00"), tenure_months=12)
    loan = LoanService(session).approve(application.id, UNDERWRITER)
    first = ScheduleRepository(session).list_instalments(loan.id)[0]
    assert (loan.approved_on, first.due_date) == (date(2031, 7, 10), date(2031, 8, 10))
