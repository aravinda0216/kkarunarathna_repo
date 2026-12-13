"""Operations views match api-contracts.schema.json (E8-S1 EodResult, E10-S2 PortfolioView)."""

import json
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest
from pydantic import BaseModel, ValidationError

from src.types.enums import Bucket
from src.types.views.operations_views import (
    BucketAggregate,
    BucketChange,
    BucketCounts,
    EodResult,
    PortfolioView,
    ProductAggregate,
)

_SCHEMA = json.loads(
    (Path(__file__).resolve().parents[4] / "specs/design/api-contracts.schema.json").read_text()
)["components"]["schemas"]


def _counts(**overrides: int) -> BucketCounts:
    values = {"CURRENT": 1, "DPD_30": 0, "DPD_60": 0, "DPD_90": 0, "NPA": 0}
    values.update(overrides)
    return BucketCounts(**values)


def _aggregates() -> list[BucketAggregate]:
    return [
        BucketAggregate(bucket=bucket, loan_count=0, outstanding_principal=Decimal("0"))
        for bucket in Bucket
    ]


@pytest.mark.parametrize(
    "model",
    [BucketChange, BucketCounts, EodResult, ProductAggregate, BucketAggregate, PortfolioView],
)
def test_fields_match_the_contract(model: type[BaseModel]) -> None:
    schema = _SCHEMA[model.__name__]
    assert set(model.model_fields) == set(schema["properties"])
    required = {name for name, field in model.model_fields.items() if field.is_required()}
    assert required == set(schema["required"])


def test_eod_result_serialises_every_bucket_key() -> None:
    result = EodResult(
        business_date=date(2027, 3, 1),
        loans_processed=1,
        bucket_changes=1,
        changes=[
            BucketChange(loan_id="LN-000001", from_bucket="CURRENT", to_bucket="DPD_30", dpd=5)
        ],
        counts_by_bucket=_counts(CURRENT=0, DPD_30=1),
        last_eod_run_at=datetime(2027, 3, 1, 9, 0, 1),
    )
    dumped: dict[str, Any] = result.model_dump(mode="json")
    assert dumped["counts_by_bucket"] == {
        "CURRENT": 0,
        "DPD_30": 1,
        "DPD_60": 0,
        "DPD_90": 0,
        "NPA": 0,
    }
    assert dumped["changes"] == [
        {"loan_id": "LN-000001", "from_bucket": "CURRENT", "to_bucket": "DPD_30", "dpd": 5}
    ]


def test_negative_counts_are_rejected() -> None:
    with pytest.raises(ValidationError):
        _counts(NPA=-1)
    with pytest.raises(ValidationError):
        BucketChange(loan_id="LN-000001", from_bucket="CURRENT", to_bucket="NPA", dpd=-1)


def test_portfolio_money_serialises_as_two_decimal_strings() -> None:
    view = PortfolioView(
        business_date=date(2027, 3, 1),
        active_loan_count=1,
        total_outstanding_principal=Decimal("350000"),
        total_overdue=Decimal("0"),
        by_product=[
            ProductAggregate(
                product_code="PERSONAL",
                product_name="Personal Loan",
                loan_count=1,
                outstanding_principal=Decimal("350000"),
            )
        ],
        by_bucket=_aggregates(),
    )
    dumped = view.model_dump(mode="json")
    assert dumped["total_outstanding_principal"] == "350000.00"
    assert dumped["total_overdue"] == "0.00"
    assert [b["bucket"] for b in dumped["by_bucket"]] == [b.value for b in Bucket]
    assert dumped["by_product"][0]["outstanding_principal"] == "350000.00"


@pytest.mark.parametrize("count", [4, 6])
def test_portfolio_requires_exactly_five_buckets(count: int) -> None:
    buckets = (_aggregates() * 2)[:count]
    with pytest.raises(ValidationError):
        PortfolioView(
            business_date=date(2027, 3, 1),
            active_loan_count=0,
            total_outstanding_principal=Decimal("0"),
            total_overdue=Decimal("0"),
            by_product=[],
            by_bucket=buckets,
        )
