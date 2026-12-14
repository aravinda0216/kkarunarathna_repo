"""Allocation value object (E8-S3)."""

import pytest
from pydantic import ValidationError

from src.types.lending import Allocation, InstalmentAllocation
from src.types.money import Money


def make_allocation() -> Allocation:
    return Allocation(
        interest_allocated=Money("1000.00"),
        principal_allocated=Money("7884.88"),
        excess_to_principal=Money("0.00"),
        lines=(InstalmentAllocation(instalment_id="INS-000001", interest=Money("1000.00")),),
    )


def test_total_is_interest_plus_principal() -> None:
    assert make_allocation().total == Money("8884.88")


def test_instalment_line_amounts_default_to_zero() -> None:
    line = make_allocation().lines[0]
    assert line.principal == Money("0.00")


def test_allocation_is_immutable() -> None:
    with pytest.raises(ValidationError):
        make_allocation().interest_allocated = Money("1.00")  # type: ignore[misc]
