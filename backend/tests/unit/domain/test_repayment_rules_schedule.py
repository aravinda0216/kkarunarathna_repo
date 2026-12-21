from datetime import date
from decimal import Decimal

import pytest

from src.domain.repayment_rules import add_months, build_schedule, emi
from src.types.lending import ScheduleLine

D = Decimal


def test_emi_reference_value() -> None:
    result = emi(D("100000.00"), D("12.00"), 12)
    assert isinstance(result, Decimal)
    assert str(result) == "8884.88"


@pytest.mark.parametrize(
    ("principal", "rate", "tenure"),
    [(D("0"), D("12.00"), 12), (D("1000.00"), D("0"), 12), (D("1000.00"), D("12.00"), 0)],
)
def test_emi_rejects_invalid_inputs(principal: Decimal, rate: Decimal, tenure: int) -> None:
    with pytest.raises(ValueError, match="must be"):
        emi(principal, rate, tenure)


def test_add_months_clamps_to_month_end() -> None:
    assert add_months(date(2027, 1, 31), 1) == date(2027, 2, 28)
    assert add_months(date(2028, 1, 31), 1) == date(2028, 2, 29)
    assert add_months(date(2027, 12, 15), 1) == date(2028, 1, 15)
    assert add_months(date(2027, 1, 31), 12) == date(2028, 1, 31)


def test_reference_schedule() -> None:
    rows = build_schedule(D("100000.00"), D("12.00"), 12, date(2027, 1, 31))
    assert len(rows) == 12
    assert all(isinstance(r, ScheduleLine) for r in rows)
    assert [r.instalment_no for r in rows] == list(range(1, 13))
    assert [r.due_date.isoformat() for r in rows] == [
        "2027-02-28", "2027-03-31", "2027-04-30", "2027-05-31", "2027-06-30", "2027-07-31",
        "2027-08-31", "2027-09-30", "2027-10-31", "2027-11-30", "2027-12-31", "2028-01-31",
    ]  # fmt: skip
    first, last = rows[0], rows[-1]
    assert (first.opening_balance, first.emi, first.interest) == (
        D("100000.00"), D("8884.88"), D("1000.00"),
    )  # fmt: skip
    assert (first.principal, first.closing_balance) == (D("7884.88"), D("92115.12"))
    assert (last.opening_balance, last.principal, last.interest) == (
        D("8796.88"), D("8796.88"), D("87.97"),
    )  # fmt: skip
    assert (last.emi, last.closing_balance) == (D("8884.85"), D("0.00"))
    assert sum(r.principal for r in rows) == D("100000.00")
    assert sum(r.interest for r in rows) == D("6618.53")
    assert sum(r.emi for r in rows) == D("106618.53")


def test_rows_chain_and_use_two_decimal_places() -> None:
    rows = build_schedule(D("100000.00"), D("12.00"), 12, date(2027, 1, 31))
    for prev, nxt in zip(rows, rows[1:], strict=False):
        assert nxt.opening_balance == prev.closing_balance
    for row in rows[:-1]:
        assert row.emi == D("8884.88")
        assert row.principal == row.emi - row.interest
    for row in rows:
        for value in (row.opening_balance, row.emi, row.principal, row.interest):
            assert value.as_tuple().exponent == -2


def test_first_instalment_is_one_month_after_approval() -> None:
    first = build_schedule(D("100000.00"), D("12.00"), 12, date(2026, 12, 12))[0]
    assert first.due_date == date(2027, 1, 12)
    assert first.closing_balance == D("92115.12")


def test_interest_rounds_half_up() -> None:
    first = build_schedule(D("12344.50"), D("12.00"), 12, date(2027, 1, 31))[0]
    assert first.interest == D("123.45")


def test_single_instalment_schedule() -> None:
    (only,) = build_schedule(D("1000.00"), D("12.00"), 1, date(2027, 1, 31))
    assert only.principal == D("1000.00")
    assert only.interest == D("10.00")
    assert only.emi == D("1010.00")
    assert only.closing_balance == D("0.00")
