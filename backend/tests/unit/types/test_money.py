from decimal import Decimal

import pytest
from pydantic import BaseModel, ValidationError

from src.types.money import Money, Rate


class Loan(BaseModel):
    amount: Money


def test_rounds_half_up_not_bankers() -> None:
    assert Money(Decimal("10.005")) == Decimal("10.01")
    assert Money(Decimal("2.345")) == Decimal("2.35")
    assert Money(Decimal("2.355")) == Decimal("2.36")


def test_exactly_two_decimal_places() -> None:
    value = Money("1500000")
    assert value.as_tuple().exponent == -2
    assert str(value) == "1500000.00"
    assert Money(7).as_tuple().exponent == -2


def test_accepts_str_int_and_decimal() -> None:
    assert Money("8884.88") == Decimal("8884.88")
    assert Money(Decimal("1")) == Decimal("1.00")


def test_negative_values_round_half_up_away_from_zero() -> None:
    assert Money(Decimal("-0.005")) == Decimal("-0.01")


def test_rejects_float_with_type_error() -> None:
    with pytest.raises(TypeError):
        Money(10.5)  # type: ignore[arg-type]


def test_rejects_bool() -> None:
    with pytest.raises(TypeError):
        Money(True)


@pytest.mark.parametrize("bad", ["abc", "NaN", "Infinity"])
def test_rejects_invalid_or_non_finite(bad: str) -> None:
    with pytest.raises(ValueError, match="decimal|finite"):
        Money(bad)


def test_pydantic_serialises_to_json_string() -> None:
    assert Loan(amount=Money("1500000")).model_dump_json() == '{"amount":"1500000.00"}'


def test_pydantic_python_dump_keeps_money() -> None:
    dumped = Loan(amount=Money("5")).model_dump()
    assert isinstance(dumped["amount"], Money)


def test_pydantic_parses_string_and_quantises() -> None:
    assert Loan.model_validate_json('{"amount": "10.005"}').amount == Decimal("10.01")


def test_pydantic_accepts_existing_money_instance() -> None:
    money = Money("3")
    assert Loan(amount=money).amount is money


def test_float_rejected_by_pydantic_model() -> None:
    with pytest.raises(ValidationError):
        Loan(amount=10.5)
    with pytest.raises(ValidationError):
        Loan.model_validate_json('{"amount": 10.5}')


def test_invalid_string_rejected_by_pydantic_model() -> None:
    with pytest.raises(ValidationError):
        Loan(amount="not-a-number")


def test_rate_is_two_places_decimal() -> None:
    rate = Rate("13.5")
    assert str(rate) == "13.50"
    with pytest.raises(TypeError):
        Rate(13.5)  # type: ignore[arg-type]
