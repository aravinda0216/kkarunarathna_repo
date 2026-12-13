"""E8-S1 AC1-AC4 / F167-F170: dpd, bucket_for and the end-of-day job."""

import json
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

import pytest
from sqlalchemy import text
from sqlalchemy.orm import Session

from src.repository.models.loan import Loan
from src.service.clock_service import ClockService
from src.service.delinquency_service import DelinquencyService
from src.types.enums import Bucket, Role
from src.types.identity import Actor
from tests.factories.applications import seed_prerequisites
from tests.factories.loans import make_scheduled_loan, pay_instalment

OPS = Actor(user_id="u-operations", role=Role.OPERATIONS, display_name="Meera Iyer")
EMI_INTEREST, EMI_PRINCIPAL = "1000.00", "7884.88"  # 100000.00 at 12% for 12 months, instalment 1


@pytest.fixture
def service(session: Session) -> DelinquencyService:
    seed_prerequisites(session)
    ClockService(session).initialise(date(2027, 3, 1))
    return DelinquencyService(session)


def set_date(session: Session, business_date: date) -> None:
    ClockService(session).initialise(business_date)
    session.flush()


def oracle_dpd(unpaid_dues: list[date], business_date: date) -> int:
    overdue = [due for due in unpaid_dues if due < business_date]
    return (business_date - min(overdue)).days if overdue else 0


def oracle_bucket(days: int) -> str:
    if days == 0:
        return "CURRENT"
    if days <= 30:
        return "DPD_30"
    if days <= 60:
        return "DPD_60"
    if days <= 90:
        return "DPD_90"
    return "NPA"


# ---- AC1: dpd ---------------------------------------------------------------------------


def test_dpd_over_hand_counted_dates(service: DelinquencyService, session: Session) -> None:
    loan, instalments = make_scheduled_loan(session)
    assert [str(i.due_date) for i in instalments[:4]] == [
        "2027-01-15",
        "2027-02-15",
        "2027-03-15",
        "2027-04-15",
    ]
    dues = [i.due_date for i in instalments]
    hard = {
        date(2027, 1, 14): 0,
        date(2027, 1, 15): 0,
        date(2027, 1, 16): 1,
        date(2027, 2, 14): 30,
        date(2027, 2, 15): 31,
        date(2027, 3, 1): 45,
        date(2027, 4, 15): 90,
        date(2027, 4, 16): 91,
    }
    for day, expected in hard.items():
        assert oracle_dpd(dues, day) == expected
        got = service.dpd(loan, day)
        assert got == expected
        assert type(got) is int
    assert service.dpd(loan, date(2027, 12, 16)) == 335
    assert service.dpd(loan, date(2026, 12, 31)) == 0


def test_dpd_does_not_touch_the_loan(service: DelinquencyService, session: Session) -> None:
    loan, _ = make_scheduled_loan(session)
    service.dpd(loan, date(2027, 3, 1))
    assert (loan.dpd, loan.bucket) == (0, "CURRENT")
    assert not session.dirty


def test_oldest_unpaid_moves_forward_as_instalments_settle(
    service: DelinquencyService, session: Session
) -> None:
    loan, instalments = make_scheduled_loan(session)
    pay_instalment(session, instalments[0], EMI_INTEREST, EMI_PRINCIPAL)
    unpaid = [i.due_date for i in instalments[1:]]
    for day in (date(2027, 2, 15), date(2027, 2, 16), date(2027, 3, 16), date(2027, 4, 1)):
        assert service.dpd(loan, day) == oracle_dpd(unpaid, day)
    assert service.dpd(loan, date(2027, 2, 15)) == 0
    assert service.dpd(loan, date(2027, 2, 16)) == 1
    assert service.dpd(loan, date(2027, 3, 16)) == 29


def test_two_payments_that_together_settle_an_instalment(
    service: DelinquencyService, session: Session
) -> None:
    loan, instalments = make_scheduled_loan(session)
    pay_instalment(session, instalments[0], "1000.00", "7000.00")
    pay_instalment(session, instalments[0], "0.00", "884.88")
    assert service.dpd(loan, date(2027, 2, 15)) == 0
    assert service.dpd(loan, date(2027, 2, 16)) == 1


@pytest.mark.parametrize(
    ("interest", "principal"),
    [("1000.00", "0.00"), ("0.00", "7884.88"), ("999.99", "7884.88"), ("1000.00", "7884.87")],
)
def test_partial_payments_do_not_settle(
    service: DelinquencyService, session: Session, interest: str, principal: str
) -> None:
    loan, instalments = make_scheduled_loan(session)
    pay_instalment(session, instalments[0], interest, principal)
    assert service.dpd(loan, date(2027, 2, 14)) == 30


@pytest.mark.parametrize(
    ("interest", "principal"),
    [("0.00", "8884.88"), ("999.99", "7885.89"), ("1500.00", "7384.88")],
)
def test_an_overpaid_component_never_covers_the_other(
    service: DelinquencyService, session: Session, interest: str, principal: str
) -> None:
    loan, instalments = make_scheduled_loan(session)
    pay_instalment(session, instalments[0], interest, principal)
    assert Decimal(interest) + Decimal(principal) >= Decimal("8884.88")
    assert service.dpd(loan, date(2027, 2, 14)) == 30


def test_a_later_instalment_paid_in_full_does_not_hide_an_earlier_one(
    service: DelinquencyService, session: Session
) -> None:
    loan, instalments = make_scheduled_loan(session)
    pay_instalment(
        session, instalments[1], str(instalments[1].interest), str(instalments[1].principal)
    )
    assert service.dpd(loan, date(2027, 3, 1)) == 45


def test_a_fully_settled_loan_has_no_dpd(service: DelinquencyService, session: Session) -> None:
    loan, instalments = make_scheduled_loan(session, state="CLOSED")
    for instalment in instalments:
        pay_instalment(session, instalment, str(instalment.interest), str(instalment.principal))
    assert service.dpd(loan, date(2028, 6, 1)) == 0
    assert service.dpd(loan, date(2027, 1, 1)) == 0


def test_month_end_due_dates(service: DelinquencyService, session: Session) -> None:
    loan, instalments = make_scheduled_loan(session, approved_on=date(2026, 12, 31))
    pay_instalment(
        session, instalments[0], str(instalments[0].interest), str(instalments[0].principal)
    )
    assert [str(i.due_date) for i in instalments[:3]] == ["2027-01-31", "2027-02-28", "2027-03-31"]
    assert service.dpd(loan, date(2027, 3, 1)) == 1
    assert service.dpd(loan, date(2027, 2, 28)) == 0


# ---- AC2: bucket_for --------------------------------------------------------------------


@pytest.mark.parametrize(
    ("days", "bucket"),
    [
        (0, Bucket.CURRENT),
        (1, Bucket.DPD_30),
        (30, Bucket.DPD_30),
        (31, Bucket.DPD_60),
        (60, Bucket.DPD_60),
        (61, Bucket.DPD_90),
        (90, Bucket.DPD_90),
        (91, Bucket.NPA),
        (3650, Bucket.NPA),
        (10**6, Bucket.NPA),
    ],
)
def test_bucket_for_boundaries(service: DelinquencyService, days: int, bucket: Bucket) -> None:
    assert service.bucket_for(days) is bucket


def test_bucket_for_every_day_up_to_400(service: DelinquencyService) -> None:
    counts: dict[str, int] = {}
    for days in range(401):
        name = service.bucket_for(days).value
        assert name == oracle_bucket(days)
        counts[name] = counts.get(name, 0) + 1
    assert counts == {"CURRENT": 1, "DPD_30": 30, "DPD_60": 30, "DPD_90": 30, "NPA": 310}


# ---- AC3: run_eod -----------------------------------------------------------------------


def audit_rows(session: Session, action: str) -> list[dict[str, object]]:
    rows = session.execute(
        text("SELECT * FROM audit_log WHERE action = :a ORDER BY id"), {"a": action}
    )
    return [dict(row._mapping) for row in rows]


def counts_of(result: object) -> dict[str, int]:
    dumped: dict[str, int] = result.counts_by_bucket.model_dump()  # type: ignore[attr-defined]
    return dumped


def reload(session: Session, *loans: Loan) -> None:
    for loan in loans:
        session.refresh(loan)


def test_run_eod_recalculates_three_loans_and_follows_the_clock(
    service: DelinquencyService, session: Session
) -> None:
    clock = ClockService(session)
    set_date(session, date(2027, 3, 1))
    a, ia = make_scheduled_loan(session, approved_on=date(2026, 12, 15))
    b, ib = make_scheduled_loan(
        session,
        amount=Decimal("60000.00"),
        months=6,
        approved_on=date(2027, 1, 1),
        product_code="VEHICLE",
        product_name="Vehicle Loan",
    )
    c, _ = make_scheduled_loan(
        session,
        amount=Decimal("300000.00"),
        rate=Decimal("13.50"),
        months=24,
        approved_on=date(2027, 2, 1),
    )
    assert clock.view().last_eod_run_at is None
    before = datetime.now(UTC).replace(tzinfo=None) - timedelta(seconds=2)

    first = service.run_eod(OPS)
    assert (first.loans_processed, first.bucket_changes) == (3, 2)
    assert counts_of(first) == {"CURRENT": 1, "DPD_30": 1, "DPD_60": 1, "DPD_90": 0, "NPA": 0}
    assert first.business_date == date(2027, 3, 1)
    assert {(x.loan_id, x.from_bucket, x.to_bucket, x.dpd) for x in first.changes} == {
        (a.id, Bucket.CURRENT, Bucket.DPD_60, 45),
        (b.id, Bucket.CURRENT, Bucket.DPD_30, 28),
    }
    reload(session, a, b, c)
    assert [(x.dpd, x.bucket) for x in (a, b, c)] == [
        (45, "DPD_60"),
        (28, "DPD_30"),
        (0, "CURRENT"),
    ]
    view = clock.view()
    assert view.last_eod_business_date == date(2027, 3, 1)
    assert view.last_eod_run_at == first.last_eod_run_at
    assert first.last_eod_run_at > before
    audit = audit_rows(session, "EOD_RUN")
    assert len(audit) == 1
    assert (audit[0]["actor_id"], audit[0]["actor_role"]) == ("u-operations", "OPERATIONS")
    assert (audit[0]["entity"], audit[0]["entity_id"]) == ("business_date", "2027-03-01")
    assert str(audit[0]["business_date"]) == "2027-03-01"
    assert "3 loans" in str(audit[0]["summary"])
    assert "2 bucket changes" in str(audit[0]["summary"])
    assert json.loads(str(audit[0]["changes"])) == {
        "CURRENT": 1,
        "DPD_30": 1,
        "DPD_60": 1,
        "DPD_90": 0,
        "NPA": 0,
    }
    dumped = first.model_dump(mode="json")
    assert set(dumped) == {
        "business_date",
        "loans_processed",
        "bucket_changes",
        "changes",
        "counts_by_bucket",
        "last_eod_run_at",
    }

    clock.advance(20)
    second = service.run_eod(OPS)
    assert (second.loans_processed, second.bucket_changes) == (3, 3)
    assert counts_of(second) == {"CURRENT": 0, "DPD_30": 1, "DPD_60": 1, "DPD_90": 1, "NPA": 0}
    assert {(x.loan_id, x.from_bucket, x.to_bucket, x.dpd) for x in second.changes} == {
        (a.id, Bucket.DPD_60, Bucket.DPD_90, 65),
        (b.id, Bucket.DPD_30, Bucket.DPD_60, 48),
        (c.id, Bucket.CURRENT, Bucket.DPD_30, 20),
    }

    clock.advance(40)
    third = service.run_eod(OPS)
    assert counts_of(third) == {"CURRENT": 0, "DPD_30": 0, "DPD_60": 1, "DPD_90": 1, "NPA": 1}
    assert third.bucket_changes == 3
    reload(session, a, b, c)
    assert [(x.dpd, x.bucket) for x in (a, b, c)] == [(105, "NPA"), (88, "DPD_90"), (60, "DPD_60")]

    pay_instalment(session, ia[0], str(ia[0].interest), str(ia[0].principal))
    fourth = service.run_eod(OPS)
    assert [(x.loan_id, x.from_bucket, x.to_bucket, x.dpd) for x in fourth.changes] == [
        (a.id, Bucket.NPA, Bucket.DPD_90, 74)
    ]
    assert counts_of(fourth) == {"CURRENT": 0, "DPD_30": 0, "DPD_60": 1, "DPD_90": 2, "NPA": 0}
    assert [r["entity_id"] for r in audit_rows(session, "EOD_RUN")] == [
        "2027-03-01",
        "2027-03-21",
        "2027-04-30",
        "2027-04-30",
    ]
    assert ib[0].due_date == date(2027, 2, 1)
    for loan in (a, b, c):
        assert loan.outstanding_principal == loan.approved_amount


def test_run_eod_at_every_bucket_boundary_and_when_repeated(
    service: DelinquencyService, session: Session
) -> None:
    today = date(2027, 6, 30)
    set_date(session, today)
    days = [0, 1, 30, 31, 60, 61, 90, 91]
    loans = {}
    for k in days:
        first_due = today - timedelta(days=k)
        loans[k], _ = make_scheduled_loan(
            session,
            amount=Decimal("30000.00"),
            months=3,
            approved_on=date(2027, 1, 1),
            due_dates=[first_due + timedelta(days=30 * i) for i in range(3)],
        )
    result = service.run_eod(OPS)
    assert counts_of(result) == {"CURRENT": 1, "DPD_30": 2, "DPD_60": 2, "DPD_90": 2, "NPA": 1}
    assert (result.loans_processed, result.bucket_changes) == (8, 7)
    for k, loan in loans.items():
        reload(session, loan)
        assert (loan.dpd, loan.bucket) == (k, oracle_bucket(k))
    assert {x.loan_id: x.to_bucket.value for x in result.changes} == {
        loans[k].id: oracle_bucket(k) for k in days if k != 0
    }
    stamps = {k: loan.updated_at for k, loan in loans.items()}

    again = service.run_eod(OPS)
    assert again.bucket_changes == 0
    assert again.changes == []
    assert again.loans_processed == 8
    assert counts_of(again) == counts_of(result)
    for k, loan in loans.items():
        reload(session, loan)
        assert (loan.dpd, loan.bucket) == (k, oracle_bucket(k))
        assert loan.updated_at == stamps[k], "an unchanged loan is not rewritten"


def test_a_dpd_change_inside_one_bucket_is_stored_without_a_bucket_change(
    service: DelinquencyService, session: Session
) -> None:
    set_date(session, date(2027, 1, 20))
    loan, _ = make_scheduled_loan(session, approved_on=date(2026, 12, 15), bucket="DPD_30", dpd=2)
    stamp = loan.updated_at
    result = service.run_eod(OPS)
    assert result.bucket_changes == 0
    reload(session, loan)
    assert (loan.dpd, loan.bucket) == (5, "DPD_30")
    assert loan.updated_at > stamp


def test_a_loan_whose_first_instalment_is_amd_002_divergent_still_ages(
    service: DelinquencyService, session: Session
) -> None:
    today = date(2027, 6, 30)
    set_date(session, today)
    loan, instalments = make_scheduled_loan(
        session,
        amount=Decimal("30000.00"),
        months=3,
        due_dates=[
            today - timedelta(days=61),
            today - timedelta(days=31),
            today - timedelta(days=1),
        ],
    )
    pay_instalment(
        session, instalments[0], "0.00", str(instalments[0].principal + instalments[0].interest)
    )
    service.run_eod(OPS)
    reload(session, loan)
    assert (loan.dpd, loan.bucket) == (61, "DPD_90")


# ---- AC4: skipped loans, repeated and empty runs ----------------------------------------


def test_closed_and_approved_loans_are_skipped_and_empty_runs_are_still_recorded(
    service: DelinquencyService, session: Session
) -> None:
    set_date(session, date(2027, 3, 1))
    closed, _ = make_scheduled_loan(session, state="CLOSED", bucket="DPD_30", dpd=12)
    approved, _ = make_scheduled_loan(session, approved_on=date(2026, 6, 1), state="APPROVED")
    empty = service.run_eod(OPS)
    assert (empty.loans_processed, empty.bucket_changes) == (0, 0)
    assert counts_of(empty) == {"CURRENT": 0, "DPD_30": 0, "DPD_60": 0, "DPD_90": 0, "NPA": 0}
    assert empty.changes == []
    assert len(audit_rows(session, "EOD_RUN")) == 1
    view = ClockService(session).view()
    assert view.last_eod_business_date == date(2027, 3, 1)
    assert view.last_eod_run_at is not None
    reload(session, closed, approved)
    assert (closed.dpd, closed.bucket, closed.state) == (12, "DPD_30", "CLOSED")
    assert (approved.dpd, approved.bucket, approved.state) == (0, "CURRENT", "APPROVED")

    active, _ = make_scheduled_loan(session, approved_on=date(2026, 12, 15))
    one = service.run_eod(OPS)
    assert (one.loans_processed, one.bucket_changes) == (1, 1)
    assert counts_of(one) == {"CURRENT": 0, "DPD_30": 0, "DPD_60": 1, "DPD_90": 0, "NPA": 0}
    two = service.run_eod(OPS)
    assert (two.loans_processed, two.bucket_changes) == (1, 0)
    assert counts_of(two) == counts_of(one)
    reload(session, active, closed, approved)
    assert (active.dpd, active.bucket) == (45, "DPD_60")
    assert (closed.dpd, closed.bucket) == (12, "DPD_30")
    assert (approved.dpd, approved.bucket) == (0, "CURRENT")
    assert [r["entity_id"] for r in audit_rows(session, "EOD_RUN")] == ["2027-03-01"] * 3

    approved.state = "ACTIVE"
    session.flush()
    three = service.run_eod(OPS)
    assert three.loans_processed == 2
    assert three.bucket_changes == 1
    reload(session, approved)
    assert approved.bucket == "NPA"
    assert approved.dpd == (date(2027, 3, 1) - date(2026, 7, 1)).days == 243
