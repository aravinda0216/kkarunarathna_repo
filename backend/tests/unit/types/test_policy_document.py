import copy
import json
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError

from src.types.policy_document import PolicyDocument, Product, ReasonCode

FIXTURE = Path(__file__).parents[2] / "fixtures" / "policy_v1.json"


@pytest.fixture
def seed() -> dict[str, Any]:
    data: dict[str, Any] = json.loads(FIXTURE.read_text(encoding="utf-8"))
    return copy.deepcopy(data)


def test_seed_parses_with_decimal_money(seed: dict[str, Any]) -> None:
    doc = PolicyDocument.model_validate(seed)
    assert doc.schema_version == 1
    assert [p.code for p in doc.products] == ["PERSONAL", "VEHICLE", "EDUCATION"]
    assert len(doc.reason_codes) == 11
    personal = doc.products[0]
    for value in (
        personal.min_monthly_income,
        personal.min_amount,
        personal.max_amount,
        personal.annual_rate,
    ):
        assert isinstance(value, Decimal)
    assert personal.annual_rate == Decimal("13.50")
    assert len(personal.required_documents) == 4


def test_json_round_trip(seed: dict[str, Any]) -> None:
    assert PolicyDocument.model_validate(seed).model_dump(mode="json") == seed


def test_reason_code_requires_non_empty_fields() -> None:
    base = {"code": "R-XYZ-01", "internal_description": "i", "customer_message": "m"}
    ReasonCode.model_validate(base)
    with pytest.raises(ValidationError, match="customer_message"):
        ReasonCode.model_validate({k: v for k, v in base.items() if k != "customer_message"})
    for field in base:
        with pytest.raises(ValidationError):
            ReasonCode.model_validate({**base, field: ""})


@pytest.mark.parametrize("field", ["min_amount", "annual_rate"])
def test_non_positive_values_rejected(seed: dict[str, Any], field: str) -> None:
    product = seed["products"][0]
    product[field] = "0.00"
    with pytest.raises(ValidationError):
        Product.model_validate(product)


def test_negative_income_and_rate_above_column_range_rejected(seed: dict[str, Any]) -> None:
    product = seed["products"][0]
    Product.model_validate({**product, "min_monthly_income": "0.00"})
    Product.model_validate({**product, "annual_rate": "99.99"})
    with pytest.raises(ValidationError, match="min_monthly_income"):
        Product.model_validate({**product, "min_monthly_income": "-0.01"})
    with pytest.raises(ValidationError, match="annual_rate"):
        Product.model_validate({**product, "annual_rate": "100.00"})


def test_float_money_rejected(seed: dict[str, Any]) -> None:
    product = seed["products"][0]
    product["annual_rate"] = 13.5
    with pytest.raises(ValidationError):
        Product.model_validate(product)


def test_unknown_field_and_empty_lists_rejected(seed: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        PolicyDocument.model_validate({**seed, "extra": 1})
    with pytest.raises(ValidationError):
        PolicyDocument.model_validate({**seed, "products": []})
