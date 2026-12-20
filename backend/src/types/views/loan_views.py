"""LoanSummary, DisbursementView and RepaymentView (api-contracts.schema.json)."""

from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field

from src.types.enums import Bucket, FundingSource, LoanState, PaymentStatus, Role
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


class LoanDetail(LoanSummary):
    """EP-26: the loan row plus its pinned policy version, totals, payoff and release."""

    policy_version: int
    total_interest: Money
    total_payable: Money
    payoff_amount: Money
    closed_on: date | None
    disbursement: DisbursementView | None


class InstalmentView(BaseModel):
    """One schedule row with what has been paid and its derived status (AMD-003)."""

    model_config = ConfigDict(frozen=True)

    instalment_no: int = Field(ge=1)
    due_date: date
    opening_balance: Money
    emi: Money
    principal: Money
    interest: Money
    closing_balance: Money
    interest_paid: Money
    principal_paid: Money
    payment_status: PaymentStatus
    overdue: bool


class ScheduleView(BaseModel):
    """EP-27: the whole repayment schedule of a loan."""

    model_config = ConfigDict(frozen=True)

    loan_id: str
    approved_amount: Money
    annual_rate: Rate
    tenure_months: int
    emi: Money
    total_principal: Money
    total_interest: Money
    total_payable: Money
    instalments: list[InstalmentView]
