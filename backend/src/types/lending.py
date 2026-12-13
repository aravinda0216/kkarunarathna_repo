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


class InstalmentAllocation(BaseModel):
    """What one repayment pays towards one instalment."""

    model_config = ConfigDict(frozen=True)

    instalment_id: str
    interest: Money = Money("0.00")
    principal: Money = Money("0.00")


class Allocation(BaseModel):
    """How a repayment splits (BR-12). principal_allocated includes excess_to_principal."""

    model_config = ConfigDict(frozen=True)

    interest_allocated: Money
    principal_allocated: Money
    excess_to_principal: Money
    lines: tuple[InstalmentAllocation, ...]

    @property
    def total(self) -> Money:
        return Money(self.interest_allocated + self.principal_allocated)
