"""LoanSummary, DisbursementView and RepaymentView (api-contracts.schema.json)."""

from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field

from src.types.enums import Bucket, FundingSource, LoanState, Role
from src.types.money import Money, Rate


class LoanSummary(BaseModel):
    """A loan row as listed by the disbursement queue and the loan list."""

    model_config = ConfigDict(frozen=True)

    id: str
    application_id: str
    applicant_id: str
    applicant_name: str
    product_code: str
    product_name: str
    approved_amount: Money
    annual_rate: Rate
    tenure_months: int
    emi: Money
    outstanding_principal: Money
    outstanding_interest: Money
    dpd: int = Field(ge=0)
    bucket: Bucket
    state: LoanState
    approved_on: date
    disbursed_on: date | None
    next_due_date: date | None
    total_overdue: Money


class DisbursementView(BaseModel):
    model_config = ConfigDict(frozen=True, from_attributes=True)

    id: str
    loan_id: str
    released_amount: Money
    funding_source: FundingSource
    reference: str
    operator_id: str
    business_date: date
    disbursed_at: datetime


class RepaymentView(BaseModel):
    model_config = ConfigDict(frozen=True, from_attributes=True)

    id: str
    loan_id: str
    amount: Money
    interest_allocated: Money
    principal_allocated: Money
    excess_to_principal: Money
    posted_by: str
    posted_by_role: Role
    business_date: date
    posted_at: datetime
