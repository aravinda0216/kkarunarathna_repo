"""E8-S4 (F180-F182): LoanQueryService reads behind the disbursement and repayment endpoints."""

from datetime import date
from decimal import Decimal

import pytest
from sqlalchemy import text
from sqlalchemy.orm import Session

from src.service.clock_service import ClockService
from src.service.loan_query_service import LoanQueryService
from src.types.enums import ApplicationState, Bucket, LoanState, Role
from src.types.errors import NotFoundError
from src.types.identity import Actor
from src.types.views.loan_views import LoanSummary
from tests.factories.applications import seed_prerequisites
from tests.factories.loans import make_scheduled_loan, pay_instalment

BUSINESS_DATE = date(2027, 2, 20)
OWNER = Actor(user_id="u-applicant-1", role=Role.APPLICANT, display_name="Asha Verma")
OTHER_APPLICANT = Actor(user_id="u-applicant-2", role=Role.APPLICANT, display_name="Rohan Mehta")
OPERATOR = Actor(user_id="u-operations", role=Role.OPERATIONS, display_name="Meera Iyer")


@pytest.fixture
def queries(session: Session) -> LoanQueryService:
    seed_prerequisites(session)
    session.execute(text("UPDATE users SET display_name = 'Asha Verma' WHERE id = 'u-applicant-1'"))
    ClockService(session).initialise(BUSINESS_DATE)
    return LoanQueryService(session)


def test_get_loan_returns_the_loan(queries: LoanQueryService, session: Session) -> None:
    loan, _ = make_scheduled_loan(session, schedule=False)
    assert queries.get_loan(loan.id) is loan


def test_get_loan_raises_not_found_for_an_unknown_id(queries: LoanQueryService) -> None:
    with pytest.raises(NotFoundError, match="Loan not found"):
        queries.get_loan("LN-999999")


def test_visible_loan_for_the_owner_and_for_operations(
    queries: LoanQueryService, session: Session
) -> None:
    loan, _ = make_scheduled_loan(session, schedule=False)
    assert queries.get_visible_loan(loan.id, OWNER) is loan
    assert queries.get_visible_loan(loan.id, OPERATOR) is loan


def test_another_applicants_loan_is_not_found(queries: LoanQueryService, session: Session) -> None:
    loan, _ = make_scheduled_loan(session, schedule=False)
    with pytest.raises(NotFoundError, match="Loan not found"):
        queries.get_visible_loan(loan.id, OTHER_APPLICANT)


def test_unknown_loan_is_not_found_for_an_applicant(queries: LoanQueryService) -> None:
    with pytest.raises(NotFoundError):
        queries.get_visible_loan("LN-999999", OWNER)


def test_application_state_reads_the_loans_application(
    queries: LoanQueryService, session: Session
) -> None:
    loan, _ = make_scheduled_loan(session, schedule=False)
    session.execute(
        text("UPDATE applications SET state = 'ACTIVE' WHERE id = :id"), {"id": loan.application_id}
    )
    session.expire_all()
    assert queries.application_state(loan) is ApplicationState.ACTIVE


def test_summary_carries_every_loan_summary_field(
    queries: LoanQueryService, session: Session
) -> None:
    loan, instalments = make_scheduled_loan(
        session, approved_on=date(2026, 12, 15), dpd=37, bucket="DPD_60"
    )
    pay_instalment(session, instalments[0], str(instalments[0].interest), "1000.00")
    summary = queries.summarise(loan)
    first = instalments[0]
    unpaid_first = first.principal - Decimal("1000.00")
    second = instalments[1]
    assert summary == LoanSummary(
        id=loan.id,
        application_id=loan.application_id,
        applicant_id="u-applicant-1",
        applicant_name="Asha Verma",
        product_code="PERSONAL",
        product_name="Personal Loan",
        approved_amount=Decimal("100000.00"),
        annual_rate=Decimal("12.00"),
        tenure_months=12,
        emi=loan.emi,
        outstanding_principal=loan.outstanding_principal,
        outstanding_interest=loan.outstanding_interest,
        dpd=37,
        bucket=Bucket.DPD_60,
        state=LoanState.ACTIVE,
        approved_on=date(2026, 12, 15),
        disbursed_on=date(2026, 12, 15),
        next_due_date=first.due_date,
        total_overdue=unpaid_first + second.principal + second.interest,
    )


def test_summary_of_a_fully_paid_schedule_has_no_next_due_date(
    queries: LoanQueryService, session: Session
) -> None:
    loan, instalments = make_scheduled_loan(session, months=1, state="CLOSED")
    pay_instalment(session, instalments[0], str(instalments[0].interest), "100000.00")
    summary = queries.summarise(loan)
    assert summary.next_due_date is None
    assert summary.total_overdue == Decimal("0.00")
    assert summary.state is LoanState.CLOSED


def test_summary_of_a_loan_closed_early_owes_nothing(
    queries: LoanQueryService, session: Session
) -> None:
    loan, instalments = make_scheduled_loan(
        session, months=3, approved_on=date(2026, 12, 15), state="CLOSED"
    )
    pay_instalment(session, instalments[0], str(instalments[0].interest), "100000.00")
    summary = queries.summarise(loan)
    assert summary.next_due_date is None
    assert summary.total_overdue == Decimal("0.00")


def test_pending_disbursements_lists_approved_loans_oldest_approval_first(
    queries: LoanQueryService, session: Session
) -> None:
    newer, _ = make_scheduled_loan(session, state="APPROVED", approved_on=date(2027, 2, 1))
    make_scheduled_loan(session, state="ACTIVE", approved_on=date(2026, 11, 1))
    make_scheduled_loan(session, state="CLOSED", approved_on=date(2026, 10, 1))
    oldest, _ = make_scheduled_loan(session, state="APPROVED", approved_on=date(2027, 1, 5))
    same_day, _ = make_scheduled_loan(session, state="APPROVED", approved_on=date(2027, 2, 1))
    page = queries.pending_disbursements(limit=50, offset=0)
    assert [item.id for item in page.items] == [oldest.id, newer.id, same_day.id]
    assert page.total == 3
    assert page.limit == 50
    assert page.offset == 0
    assert all(item.state is LoanState.APPROVED for item in page.items)
    assert all(item.disbursed_on is None for item in page.items)


def test_pending_disbursements_pages_the_window(
    queries: LoanQueryService, session: Session
) -> None:
    ids = [
        make_scheduled_loan(session, state="APPROVED", approved_on=date(2027, 1, day))[0].id
        for day in (3, 4, 5)
    ]
    page = queries.pending_disbursements(limit=1, offset=1)
    assert [item.id for item in page.items] == [ids[1]]
    assert page.total == 3
    assert page.limit == 1
    assert page.offset == 1


def test_pending_disbursements_is_empty_without_approved_loans(
    queries: LoanQueryService,
) -> None:
    page = queries.pending_disbursements(limit=50, offset=0)
    assert page.items == []
    assert page.total == 0
