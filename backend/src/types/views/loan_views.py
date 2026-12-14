"""DisbursementView and RepaymentView (api-contracts.schema.json)."""

from datetime import date, datetime

from pydantic import BaseModel, ConfigDict

from src.types.enums import FundingSource, Role
from src.types.money import Money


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
