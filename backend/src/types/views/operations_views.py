"""Operations read models: the EOD summary and the portfolio view (api-contracts.schema.json)."""

from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field

from src.types.enums import Bucket
from src.types.money import Money


class BucketChange(BaseModel):
    """One loan whose delinquency bucket changed during an EOD run."""

    model_config = ConfigDict(frozen=True)

    loan_id: str
    from_bucket: Bucket
    to_bucket: Bucket
    dpd: int = Field(ge=0)


class BucketCounts(BaseModel):
    """Loans per delinquency bucket; every bucket is always present."""

    model_config = ConfigDict(frozen=True)

    CURRENT: int = Field(ge=0)
    DPD_30: int = Field(ge=0)
    DPD_60: int = Field(ge=0)
    DPD_90: int = Field(ge=0)
    NPA: int = Field(ge=0)


class EodResult(BaseModel):
    model_config = ConfigDict(frozen=True)

    business_date: date
    loans_processed: int = Field(ge=0)
    bucket_changes: int = Field(ge=0)
    changes: list[BucketChange]
    counts_by_bucket: BucketCounts
    last_eod_run_at: datetime


class ProductAggregate(BaseModel):
    model_config = ConfigDict(frozen=True)

    product_code: str
    product_name: str
    loan_count: int = Field(ge=0)
    outstanding_principal: Money


class BucketAggregate(BaseModel):
    model_config = ConfigDict(frozen=True)

    bucket: Bucket
    loan_count: int = Field(ge=0)
    outstanding_principal: Money


class PortfolioView(BaseModel):
    model_config = ConfigDict(frozen=True)

    business_date: date
    active_loan_count: int = Field(ge=0)
    total_outstanding_principal: Money
    total_overdue: Money
    by_product: list[ProductAggregate]
    by_bucket: list[BucketAggregate] = Field(min_length=5, max_length=5)
