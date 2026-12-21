"""BR-12 / E8-S3 AC1-AC2: interest-first allocation as a pure domain rule (no session)."""

from datetime import date
from decimal import Decimal

import pytest
from src.domain.repayment_rules import AllocationSlot, allocate, validate_repayment_amount

from src.types.errors import ValidationError

D = Decimal
DUE = date(2027, 2, 28)
TODAY = date(2027, 2, 28)


def slot(
    number: int, due: date, interest: str = "1000.00", principal: str = "7884.88"
) -> AllocationSlot:
    return AllocationSlot(
        instalment_id=f"INS-{number}",
        due_date=due,
        interest_left=D(interest),
        principal_left=D(principal),
    )


def test_full_emi_pays_interest_then_principal_of_the_due_instalment() -> None:
    result = allocate([slot(1, DUE)], D("8884.88"), TODAY)
    assert (result.interest_allocated, result.principal_allocated) == (D("1000.00"), D("7884.88"))
    assert result.excess_to_principal == D("0.00")


def test_partial_payment_goes_to_interest_first() -> None:
    result = allocate([slot(1, DUE)], D("600.00"), TODAY)
    assert (result.interest_allocated, result.principal_allocated) == (D("600.00"), D("0.00"))


def test_interest_of_every_due_instalment_comes_before_any_principal() -> None:
    slots = [slot(1, date(2027, 1, 31)), slot(2, DUE)]
    result = allocate(slots, D("2500.00"), TODAY)
    assert result.interest_allocated == D("2000.00")
    assert [(line.instalment_id, line.principal) for line in result.lines] == [
        ("INS-1", D("500.00")),
        ("INS-2", D("0.00")),
    ]


def test_rest_beyond_the_next_instalment_is_excess_to_principal() -> None:
    slots = [slot(1, DUE), slot(2, date(2027, 3, 31)), slot(3, date(2027, 4, 30))]
    result = allocate(slots, D("17769.76") + D("100.00"), TODAY)
    assert result.excess_to_principal == D("100.00")
    assert result.lines[-1].instalment_id == "INS-3"


def test_paying_more_than_is_owed_is_rejected() -> None:
    with pytest.raises(ValidationError, match="exceeds"):
        allocate([slot(1, DUE)], D("8884.89"), TODAY)


@pytest.mark.parametrize("amount", [D("0.00"), D("-1.00"), D("10.001"), D("NaN")])
def test_invalid_amounts_are_rejected(amount: Decimal) -> None:
    with pytest.raises(ValidationError):
        validate_repayment_amount(amount)


def test_valid_amount_passes() -> None:
    validate_repayment_amount(D("8884.88"))
