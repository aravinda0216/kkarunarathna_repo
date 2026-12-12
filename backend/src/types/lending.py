"""Lending value objects shared by the service layer (data-models.md 3.15)."""

from datetime import date

from pydantic import BaseModel, ConfigDict, Field

from src.types.money import Money


class ScheduleLine(BaseModel):
    """One instalment of a repayment schedule; every amount is a 2-dp Decimal."""

    model_config = ConfigDict(frozen=True)

    instalment_no: int = Field(ge=1)
    due_date: date
    opening_balance: Money
    emi: Money
    principal: Money
    interest: Money
    closing_balance: Money
