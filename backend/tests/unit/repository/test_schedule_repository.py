"""E7-S2 AC2, AC3 / F150, F151: append-only schedules and component-wise unpaid detection."""

import re
from datetime import date
from decimal import Decimal

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DatabaseError, IntegrityError
from sqlalchemy.orm import Session

from src.domain.repayment_rules import build_schedule
from src.repository.models.loan import Instalment, InstalmentPayment
from src.repository.schedule_repository import ScheduleRepository
from src.types.errors import AppendOnlyViolationError
from tests.factories.applications import NOW, next_id, seed_prerequisites
from tests.factories.loans import make_loan, make_repayment

FORBIDDEN = re.compile(r"^(update|delete|remove|edit|modify|replace|set|clear|purge|save)(_|$)")


@pytest.fixture
def repository(session: Session) -> ScheduleRepository:
    seed_prerequisites(session)
    return ScheduleRepository(session)


def test_public_api_has_no_mutating_method(repository: ScheduleRepository) -> None:
    names = [
        n for n in dir(repository) if not n.startswith("_") and callable(getattr(repository, n))
    ]
    assert {"add_schedule", "list_instalments", "unpaid_instalments"} <= set(names)
    assert not [n for n in names if FORBIDDEN.match(n)]


def test_schedule_round_trips_in_order(repository: ScheduleRepository, session: Session) -> None:
    loan = make_loan(session)
    lines = build_schedule(Decimal("100000.00"), Decimal("12.00"), 12, date(2026, 12, 12))
    created = repository.add_schedule(loan.id, lines)
    session.commit()
    assert len(created) == 12
    stored = repository.list_instalments(loan.id)
    assert [i.instalment_no for i in stored] == list(range(1, 13))
    for instalment, line in zip(stored, lines, strict=True):
        assert instalment.due_date == line.due_date
        assert instalment.emi == line.emi
        assert instalment.principal == line.principal
        assert instalment.interest == line.interest
        assert isinstance(instalment.emi, Decimal)
    assert re.fullmatch(r"INS-\d{6}", stored[0].id)
    assert sum(i.principal for i in stored) == Decimal("100000.00")
    assert repository.list_instalments("LN-999999") == []


def test_a_second_schedule_for_a_loan_is_rejected(
    repository: ScheduleRepository, session: Session
) -> None:
    loan = make_loan(session)
    lines = build_schedule(Decimal("60000.00"), Decimal("12.00"), 6, date(2026, 6, 30))
    repository.add_schedule(loan.id, lines)
    with pytest.raises(IntegrityError):
        repository.add_schedule(loan.id, lines)
    session.rollback()


@pytest.mark.parametrize(
    ("attribute", "value"), [("interest", Decimal("0.01")), ("due_date", date(2031, 1, 1))]
)
def test_orm_update_of_an_instalment_raises(
    repository: ScheduleRepository, session: Session, attribute: str, value: object
) -> None:
    loan = make_loan(session)
    repository.add_schedule(
        loan.id, build_schedule(Decimal("60000.00"), Decimal("12.00"), 6, date(2026, 6, 30))
    )
    session.commit()
    instalment = repository.list_instalments(loan.id)[0]
    setattr(instalment, attribute, value)
    with pytest.raises(AppendOnlyViolationError):
        session.flush()
    session.rollback()


def test_orm_delete_of_an_instalment_raises(
    repository: ScheduleRepository, session: Session
) -> None:
    loan = make_loan(session)
    repository.add_schedule(
        loan.id, build_schedule(Decimal("60000.00"), Decimal("12.00"), 6, date(2026, 6, 30))
    )
    session.commit()
    session.delete(repository.list_instalments(loan.id)[0])
    with pytest.raises(AppendOnlyViolationError):
        session.flush()
    session.rollback()


def test_raw_sql_mutation_of_schedule_and_payments_aborts(
    repository: ScheduleRepository, session: Session
) -> None:
    loan = make_loan(session)
    repository.add_schedule(
        loan.id, build_schedule(Decimal("60000.00"), Decimal("12.00"), 6, date(2026, 6, 30))
    )
    instalment = repository.list_instalments(loan.id)[0]
    repayment = make_repayment(session, loan.id, Decimal("100.00"))
    repository.add_payment(
        InstalmentPayment(
            id=next_id(session, "IPY"),
            instalment_id=instalment.id,
            repayment_id=repayment.id,
            interest_paid=Decimal("1.00"),
            principal_paid=Decimal("1.00"),
            created_at=NOW,
        )
    )
    session.commit()
    statements = [
        "UPDATE instalments SET emi='1.00'",
        "DELETE FROM instalments",
        "UPDATE instalment_payments SET interest_paid='1'",
        "DELETE FROM instalment_payments",
        "INSERT OR REPLACE INTO instalments (id, loan_id, instalment_no, due_date, "
        "opening_balance, "
        f"emi, principal, interest, closing_balance) VALUES ('{instalment.id}', '{loan.id}', 1, "
        "'2030-01-01', '1', '1', '1', '0', '0')",
    ]
    for statement in statements:
        with pytest.raises(DatabaseError, match="append-only"):
            session.execute(text(statement))
        session.rollback()


def test_orm_update_and_delete_of_a_payment_raise(
    repository: ScheduleRepository, session: Session
) -> None:
    loan = make_loan(session)
    repository.add_schedule(
        loan.id, build_schedule(Decimal("60000.00"), Decimal("12.00"), 6, date(2026, 6, 30))
    )
    instalment = repository.list_instalments(loan.id)[0]
    repayment = make_repayment(session, loan.id, Decimal("100.00"))
    payment = repository.add_payment(
        InstalmentPayment(
            id=next_id(session, "IPY"),
            instalment_id=instalment.id,
            repayment_id=repayment.id,
            interest_paid=Decimal("1.00"),
            principal_paid=Decimal("1.00"),
            created_at=NOW,
        )
    )
    session.commit()
    payment.interest_paid = Decimal("2.00")
    with pytest.raises(AppendOnlyViolationError):
        session.flush()
    session.rollback()
    session.delete(session.get(InstalmentPayment, payment.id))
    with pytest.raises(AppendOnlyViolationError):
        session.flush()
    session.rollback()


def test_unpaid_instalments_use_the_component_wise_rule(
    repository: ScheduleRepository, session: Session
) -> None:
    loan, other = make_loan(session), make_loan(session)
    for target in (loan, other):
        repository.add_schedule(
            target.id, build_schedule(Decimal("60000.00"), Decimal("12.00"), 6, date(2026, 6, 30))
        )
    ins = {i.instalment_no: i for i in repository.list_instalments(loan.id)}
    oth = {i.instalment_no: i for i in repository.list_instalments(other.id)}
    assert [i.instalment_no for i in repository.unpaid_instalments(loan.id)] == [1, 2, 3, 4, 5, 6]
    assert repository.unpaid_instalments("LN-999999") == []
    first, second, third = (make_repayment(session, loan.id, Decimal("100.00")) for _ in range(3))

    def pay(
        repayment_id: str, instalment: Instalment, interest: Decimal, principal: Decimal
    ) -> None:
        repository.add_payment(
            InstalmentPayment(
                id=next_id(session, "IPY"),
                instalment_id=instalment.id,
                repayment_id=repayment_id,
                interest_paid=interest,
                principal_paid=principal,
                created_at=NOW,
            )
        )

    pay(first.id, ins[1], ins[1].interest, ins[1].principal)  # settled in one payment
    pay(first.id, ins[2], ins[2].interest, Decimal("0.00"))  # interest only
    pay(first.id, ins[3], ins[3].interest, Decimal("0.00"))
    pay(second.id, ins[3], Decimal("0.00"), ins[3].principal)  # settled across two payments
    pay(second.id, ins[4], ins[4].interest - Decimal("0.01"), ins[4].principal)  # a paisa short
    pay(third.id, ins[5], ins[5].interest + Decimal("5.00"), ins[5].principal + Decimal("5.00"))
    pay(third.id, ins[6], Decimal("0.00"), ins[6].principal + ins[6].interest)  # divergent case
    settled_elsewhere = make_repayment(session, other.id, Decimal("100.00"))
    pay(settled_elsewhere.id, oth[1], oth[1].interest, oth[1].principal)
    pay(settled_elsewhere.id, oth[2], oth[2].interest, oth[2].principal)
    session.commit()
    unpaid = repository.unpaid_instalments(loan.id)
    assert [i.instalment_no for i in unpaid] == [2, 4, 6]
    assert [i.due_date for i in unpaid] == sorted(i.due_date for i in unpaid)
    assert [i.instalment_no for i in repository.unpaid_instalments(other.id)] == [3, 4, 5, 6]
    assert session.execute(text("SELECT COUNT(*) FROM instalment_payments")).scalar() == 9
    unchanged = {i.instalment_no: i.emi for i in repository.list_instalments(loan.id)}
    assert unchanged == {no: ins[no].emi for no in ins}


def test_paid_totals_sum_every_payment_per_instalment(
    repository: ScheduleRepository, session: Session
) -> None:
    from tests.factories.loans import make_scheduled_loan, pay_instalment

    loan, instalments = make_scheduled_loan(session)
    other, other_instalments = make_scheduled_loan(session)
    pay_instalment(session, instalments[0], "400.00", "1000.00")
    pay_instalment(session, instalments[0], "600.00", "0.00")
    pay_instalment(session, instalments[2], "0.00", "5.50")
    pay_instalment(session, other_instalments[0], "1.00", "2.00")
    assert repository.paid_totals(loan.id) == {
        instalments[0].id: (Decimal("1000.00"), Decimal("1000.00")),
        instalments[2].id: (Decimal("0.00"), Decimal("5.50")),
    }
    assert repository.paid_totals(other.id) == {
        other_instalments[0].id: (Decimal("1.00"), Decimal("2.00"))
    }


def test_paid_totals_are_empty_for_an_unpaid_loan(
    repository: ScheduleRepository, session: Session
) -> None:
    from tests.factories.loans import make_scheduled_loan

    loan, _ = make_scheduled_loan(session)
    assert repository.paid_totals(loan.id) == {}
