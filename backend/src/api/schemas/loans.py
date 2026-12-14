"""Repayment and disbursement request bodies and response wrappers (EP-29, EP-31)."""

import re
from datetime import date
from decimal import Decimal
from typing import Annotated, Any, Final, Self

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, WithJsonSchema, field_validator

from src.types.enums import ApplicationState, Bucket, FundingSource, LoanState
from src.types.money import Money
from src.types.views.loan_views import DisbursementView, LoanSummary, RepaymentView

MONEY_INPUT_PATTERN: Final = r"^\d{1,12}(\.\d{1,2})?$"
_MONEY_INPUT = re.compile(MONEY_INPUT_PATTERN)
_NOT_A_MONEY_STRING: Final = (
    'Must be a decimal string with at most 2 decimal places, e.g. "8884.88"'
)


def _require_money_string(value: Any) -> Any:
    """api-contracts 1.2: money requests are JSON strings; JSON numbers are refused."""
    if not isinstance(value, str) or _MONEY_INPUT.fullmatch(value) is None:
        raise ValueError(_NOT_A_MONEY_STRING)
    return value


MoneyInput = Annotated[
    Money,
    BeforeValidator(_require_money_string),
    WithJsonSchema({"type": "string", "pattern": MONEY_INPUT_PATTERN, "example": "8884.88"}),
]


class RepaymentRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    amount: MoneyInput

    @field_validator("amount")
    @classmethod
    def _positive(cls, amount: Money) -> Money:
        if amount <= Decimal("0"):
            raise ValueError("Must be greater than zero")
        return amount


class DisburseRequest(BaseModel):
    """`amount`, when given, must equal the approved amount (checked by the service)."""

    model_config = ConfigDict(extra="forbid")

    funding_source: FundingSource
    amount: MoneyInput | None = None


class DisbursementResult(BaseModel):
    model_config = ConfigDict(frozen=True)

    disbursement: DisbursementView
    loan_state: LoanState
    application_state: ApplicationState


class RepaymentResult(BaseModel):
    model_config = ConfigDict(frozen=True)

    repayment: RepaymentView
    outstanding_principal: Money
    outstanding_interest: Money
    dpd: int = Field(ge=0)
    bucket: Bucket
    loan_state: LoanState
    next_due_date: date | None
    total_overdue: Money

    @classmethod
    def of(cls, repayment: RepaymentView, loan: LoanSummary) -> Self:
        """The posted repayment with the loan's balances and bucket after posting."""
        return cls(
            repayment=repayment,
            outstanding_principal=loan.outstanding_principal,
            outstanding_interest=loan.outstanding_interest,
            dpd=loan.dpd,
            bucket=loan.bucket,
            loan_state=loan.state,
            next_due_date=loan.next_due_date,
            total_overdue=loan.total_overdue,
        )
