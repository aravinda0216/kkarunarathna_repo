"""E8-S3 / F175-F179: interest-first allocation, bucket recalculation and closure."""

from datetime import date
from decimal import Decimal

import pytest
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st
from sqlalchemy import Engine, text
from sqlalchemy.orm import Session, sessionmaker

from src.repository.application_repository import ApplicationRepository
from src.repository.loan_repository import LoanRepository
from src.repository.repayment_repository import RepaymentRepository
from src.repository.schedule_repository import ScheduleRepository
from src.service.repayment_service import RepaymentService
from src.types.enums import LoanState
from src.types.errors import InvalidStateTransitionError, NotFoundError, ValidationError
from tests.factories.repayments import (
    APPLICANT,
    FIRST_DUE,
    OPERATIONS,
    audit_actions,
    money,
    seed_active_loan,
)


def count(session: Session, table: str) -> int:
    return int(session.execute(text(f"SELECT count(*) FROM {table}")).scalar_one())


def payments_of(session: Session, repayment_id: str) -> list[tuple[str, Decimal, Decimal]]:
    rows = session.execute(
        text(
            "SELECT instalment_id, interest_paid, principal_paid FROM instalment_payments "
            "WHERE repayment_id = :r ORDER BY id"
        ),
        {"r": repayment_id},
    )
    return [(str(r[0]), Decimal(str(r[1])), Decimal(str(r[2]))) for r in rows]


# ---- AC1 / AC3: allocation and the stored row ---------------------------------------------


def test_full_emi_pays_interest_then_principal(session: Session) -> None:
    loan, instalments = seed_active_loan(session)
    repayment = RepaymentService(session).post(loan.id, money("8884.88"), OPERATIONS)
    assert repayment.interest_allocated == money("1000.00")
    assert repayment.principal_allocated == money("7884.88")
    assert repayment.excess_to_principal == money("0.00")
    assert loan.outstanding_principal == money("92115.12")
    assert loan.outstanding_interest == money("0.00")
    assert (loan.dpd, loan.bucket) == (0, "CURRENT")
    assert payments_of(session, repayment.id) == [
        (instalments[0].id, money("1000.00"), money("7884.88"))
    ]


def test_repayment_row_records_poster_and_business_date(session: Session) -> None:
    loan, _ = seed_active_loan(session)
    repayment = RepaymentService(session).post(loan.id, money("8884.88"), APPLICANT)
    stored = RepaymentRepository(session).list_for_loan(loan.id)
    assert stored == [repayment]
    assert (repayment.posted_by, repayment.posted_by_role) == ("u-applicant-1", "APPLICANT")
    assert repayment.business_date == FIRST_DUE
    assert repayment.amount == money("8884.88")
    assert repayment.interest_allocated + repayment.principal_allocated == repayment.amount
    assert audit_actions(session, loan.id) == ["REPAYMENT_POSTED"]


# ---- AC2: partial payments and validation -------------------------------------------------


def test_partial_payment_goes_to_interest_only(session: Session) -> None:
    loan, _ = seed_active_loan(session)
    repayment = RepaymentService(session).post(loan.id, money("600.00"), OPERATIONS)
    assert (repayment.interest_allocated, repayment.principal_allocated) == (
        money("600.00"),
        money("0.00"),
    )
    assert loan.outstanding_principal == money("100000.00")
    assert loan.outstanding_interest == money("400.00")


def test_second_partial_payment_continues_where_the_first_stopped(session: Session) -> None:
    loan, _ = seed_active_loan(session)
    service = RepaymentService(session)
    service.post(loan.id, money("600.00"), OPERATIONS)
    second = service.post(loan.id, money("1000.00"), OPERATIONS)
    assert (second.interest_allocated, second.principal_allocated) == (
        money("400.00"),
        money("600.00"),
    )
    assert loan.outstanding_principal == money("99400.00")


@pytest.mark.parametrize(
    "amount",
    [
        money("0.00"),
        money("-5.00"),
        money("10.001"),
        money("0.005"),
        Decimal("NaN"),
        Decimal("Infinity"),
        100.5,
        "100.00",
        True,
    ],
)
def test_invalid_amounts_are_rejected_without_writes(session: Session, amount: object) -> None:
    loan, _ = seed_active_loan(session)
    with pytest.raises(ValidationError):
        RepaymentService(session).post(loan.id, amount, OPERATIONS)  # type: ignore[arg-type]
    assert count(session, "repayments") == 0
    assert count(session, "instalment_payments") == 0
    assert audit_actions(session, loan.id) == []


def test_trailing_zeros_beyond_two_places_are_still_exact(session: Session) -> None:
    loan, _ = seed_active_loan(session)
    repayment = RepaymentService(session).post(loan.id, money("600.000"), OPERATIONS)
    assert repayment.amount == money("600.00")


def test_amount_above_everything_owed_is_rejected_without_writes(session: Session) -> None:
    loan, _ = seed_active_loan(session)
    with pytest.raises(ValidationError):
        RepaymentService(session).post(loan.id, money("200000.00"), OPERATIONS)
    assert count(session, "repayments") == 0
    assert loan.outstanding_principal == money("100000.00")


# ---- allocation order across several instalments ------------------------------------------


def test_interest_of_all_due_instalments_precedes_their_principal(session: Session) -> None:
    loan, instalments = seed_active_loan(session, today=date(2027, 2, 12))
    first, second = instalments[0], instalments[1]
    paid = first.interest + second.interest + Decimal("500.00")
    repayment = RepaymentService(session).post(loan.id, paid, OPERATIONS)
    assert repayment.interest_allocated == first.interest + second.interest
    assert repayment.principal_allocated == money("500.00")
    assert payments_of(session, repayment.id) == [
        (first.id, first.interest, money("500.00")),
        (second.id, second.interest, money("0.00")),
    ]


def test_payment_with_nothing_due_prepays_the_next_instalment_first(session: Session) -> None:
    loan, instalments = seed_active_loan(session, today=date(2026, 12, 20))
    first, second = instalments[0], instalments[1]
    amount = first.emi + money("115.12")
    repayment = RepaymentService(session).post(loan.id, amount, OPERATIONS)
    assert repayment.interest_allocated == first.interest
    assert repayment.principal_allocated == first.principal + money("115.12")
    assert repayment.excess_to_principal == money("115.12")
    assert payments_of(session, repayment.id) == [
        (first.id, first.interest, first.principal),
        (second.id, money("0.00"), money("115.12")),
    ]
    assert loan.outstanding_principal == money("100000.00") - first.principal - money("115.12")
    assert loan.outstanding_interest == money("0.00")


def test_oldest_instalment_is_settled_before_later_principal_is_touched(session: Session) -> None:
    loan, instalments = seed_active_loan(session, today=date(2027, 2, 12))
    first, second = instalments[0], instalments[1]
    amount = first.interest + second.interest + first.principal
    RepaymentService(session).post(loan.id, amount, OPERATIONS)
    unpaid = [i.id for i in ScheduleRepository(session).unpaid_instalments(loan.id)]
    assert first.id not in unpaid
    assert unpaid[0] == second.id


# ---- BR-13: bucket recalculation ----------------------------------------------------------


def test_bucket_is_recalculated_after_each_posting(session: Session) -> None:
    loan, instalments = seed_active_loan(session, today=date(2027, 2, 20))
    first, second = instalments[0], instalments[1]
    loan.dpd, loan.bucket = 39, "DPD_60"
    service = RepaymentService(session)
    service.post(loan.id, first.interest + second.interest + first.principal, OPERATIONS)
    assert (loan.dpd, loan.bucket) == (8, "DPD_30")
    service.post(loan.id, money("1.00"), OPERATIONS)
    assert (loan.dpd, loan.bucket) == (8, "DPD_30")


def test_clearing_every_overdue_instalment_returns_the_loan_to_current(session: Session) -> None:
    loan, instalments = seed_active_loan(session, today=date(2027, 2, 12))
    loan.dpd, loan.bucket = 31, "DPD_60"
    RepaymentService(session).post(
        loan.id, instalments[0].emi + instalments[1].interest, OPERATIONS
    )
    assert (loan.dpd, loan.bucket) == (0, "CURRENT")


# ---- AC4: closure and rejected states -----------------------------------------------------


def test_repaying_everything_closes_loan_and_application(session: Session) -> None:
    loan, instalments = seed_active_loan(session, today=date(2028, 1, 12))
    total = sum((i.emi for i in instalments), money("0.00"))
    repayment = RepaymentService(session).post(loan.id, total, OPERATIONS)
    assert repayment.principal_allocated == money("100000.00")
    assert loan.state == LoanState.CLOSED.value
    assert loan.closed_on == date(2028, 1, 12)
    assert (loan.outstanding_principal, loan.outstanding_interest) == (money("0.00"),) * 2
    application = ApplicationRepository(session).get(loan.application_id)
    assert application is not None
    assert application.state == "CLOSED"
    assert audit_actions(session, loan.id) == ["REPAYMENT_POSTED", "LOAN_CLOSED"]


def test_prepaying_all_principal_closes_the_loan(session: Session) -> None:
    loan, instalments = seed_active_loan(session, today=date(2026, 12, 20))
    payoff = money("100000.00") + instalments[0].interest
    RepaymentService(session).post(loan.id, payoff, OPERATIONS)
    assert loan.state == LoanState.CLOSED.value


def test_posting_to_a_closed_loan_is_rejected(session: Session) -> None:
    loan, instalments = seed_active_loan(session, today=date(2028, 1, 12))
    service = RepaymentService(session)
    service.post(loan.id, sum((i.emi for i in instalments), money("0.00")), OPERATIONS)
    before = count(session, "repayments")
    with pytest.raises(InvalidStateTransitionError):
        service.post(loan.id, money("1.00"), OPERATIONS)
    assert count(session, "repayments") == before


@pytest.mark.parametrize("state", [s.value for s in LoanState if s is not LoanState.ACTIVE])
def test_every_non_active_state_is_rejected_without_writes(session: Session, state: str) -> None:
    loan, _ = seed_active_loan(session)
    loan.state = state
    with pytest.raises(InvalidStateTransitionError):
        RepaymentService(session).post(loan.id, money("100.00"), OPERATIONS)
    assert count(session, "repayments") == 0
    assert count(session, "instalment_payments") == 0
    assert audit_actions(session, loan.id) == []


def test_unknown_loan_is_not_found(session: Session) -> None:
    seed_active_loan(session)
    with pytest.raises(NotFoundError):
        RepaymentService(session).post("LN-999999", money("100.00"), OPERATIONS)


# ---- rows are only ever appended ----------------------------------------------------------


def test_postings_never_modify_earlier_rows(session: Session) -> None:
    loan, _ = seed_active_loan(session)
    service = RepaymentService(session)
    first = service.post(loan.id, money("600.00"), OPERATIONS)
    snapshot = (first.interest_allocated, first.principal_allocated, first.amount)
    service.post(loan.id, money("5000.00"), OPERATIONS)
    assert (first.interest_allocated, first.principal_allocated, first.amount) == snapshot
    assert count(session, "repayments") == 2
    assert LoanRepository(session).get(loan.id) is loan


# ---- properties ---------------------------------------------------------------------------


@settings(
    max_examples=40, deadline=None, suppress_health_check=[HealthCheck.function_scoped_fixture]
)
@given(
    amounts=st.lists(st.integers(min_value=1, max_value=4_000_000), min_size=1, max_size=6),
    day_offset=st.integers(min_value=-30, max_value=400),
)
def test_allocations_always_sum_to_the_amount_and_never_overdraw(
    engine: Engine, amounts: list[int], day_offset: int
) -> None:
    today = date.fromordinal(FIRST_DUE.toordinal() + day_offset)
    with sessionmaker(bind=engine, expire_on_commit=False)() as session:
        loan, _ = seed_active_loan(session, today=today)
        service = RepaymentService(session)
        for cents in amounts:
            amount = Decimal(cents) / 100
            try:
                repayment = service.post(loan.id, amount, OPERATIONS)
            except (ValidationError, InvalidStateTransitionError):
                continue
            assert repayment.interest_allocated + repayment.principal_allocated == amount
            assert repayment.excess_to_principal <= repayment.principal_allocated
            assert loan.outstanding_principal >= 0
            assert loan.outstanding_interest >= 0
        session.rollback()
