"""Typed policy document (data-models.md section 4). Cross-field rules live in policy_validation."""

from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from src.types.money import Money, Rate

_CODE = r"^[A-Z][A-Z0-9_]{1,19}$"
_DOC_TYPE = r"^[A-Z][A-Z0-9_]{1,39}$"
_REASON_CODE = r"^[A-Z]-[A-Z]{2,4}-[0-9]{2}$"


class RequiredDocument(BaseModel):
    model_config = ConfigDict(extra="forbid")

    document_type: str = Field(pattern=_DOC_TYPE)
    label: str = Field(min_length=1, max_length=80)


_MAX_ANNUAL_RATE = Decimal("99.99")  # loans.annual_rate is Numeric(5,2); matches the editor


class Product(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: str = Field(pattern=_CODE)
    name: str = Field(min_length=1, max_length=60)
    min_monthly_income: Money
    min_age: int = Field(ge=18, le=100)
    max_age: int = Field(ge=18, le=100)
    min_amount: Money
    max_amount: Money
    min_tenure_months: int = Field(ge=1, le=600)
    max_tenure_months: int = Field(ge=1, le=600)
    annual_rate: Rate
    auto_approve_score: int = Field(ge=300, le=900)
    auto_reject_score: int = Field(ge=300, le=900)
    required_documents: list[RequiredDocument] = Field(min_length=1)

    @field_validator("min_amount", "annual_rate")
    @classmethod
    def _positive(cls, value: Decimal) -> Decimal:
        if value <= 0:
            raise ValueError("Value must be greater than 0")
        return value

    @field_validator("min_monthly_income")
    @classmethod
    def _income_not_negative(cls, value: Decimal) -> Decimal:
        if value < 0:
            raise ValueError("Value must not be negative")
        return value

    @field_validator("annual_rate")
    @classmethod
    def _rate_fits_column(cls, value: Decimal) -> Decimal:
        if value > _MAX_ANNUAL_RATE:
            raise ValueError("Value must be at most 99.99")
        return value


class ReasonCode(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: str = Field(pattern=_REASON_CODE)
    internal_description: str = Field(min_length=1, max_length=300)
    customer_message: str = Field(min_length=1, max_length=300)


class PolicyDocument(BaseModel):
    """Immutable JSON snapshot of products, thresholds, checklists and reason codes."""

    model_config = ConfigDict(extra="forbid")

    schema_version: int = Field(ge=1)
    products: list[Product] = Field(min_length=1)
    reason_codes: list[ReasonCode] = Field(min_length=1)
