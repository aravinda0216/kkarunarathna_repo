"""Typed shape of backend/seed/scenarios.json. Every day is an offset from the business date."""

import json
from pathlib import Path
from typing import Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

from src.types.enums import Bucket, DecisionOutcome, FundingSource
from src.types.identifiers import StrictAadhaar, StrictPan
from src.types.money import Money


class RepaymentScenario(BaseModel):
    """Post `emis` whole instalment amounts of the loan on the day `day_offset`."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    day_offset: int = Field(le=0)
    emis: int = Field(ge=1, le=12)


class LoanScenario(BaseModel):
    """Verify documents, approve and disburse on `approve_day_offset`, then repay."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    approve_day_offset: int = Field(le=0)
    repayments: list[RepaymentScenario]
    expected_bucket: Bucket


class ApplicationScenario(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, hide_input_in_errors=True)

    key: str = Field(min_length=1)
    applicant_id: str
    product_code: str
    amount: Money
    tenure_months: int = Field(ge=1)
    declared_monthly_income: Money
    age_years: int = Field(ge=1, le=120)
    pan: StrictPan
    aadhaar: StrictAadhaar
    submit_day_offset: int = Field(le=0)
    expected_outcome: DecisionOutcome
    loan: LoanScenario | None = None

    @model_validator(mode="after")
    def _loan_days_in_order(self) -> Self:
        if self.loan is None:
            return self
        days = [self.submit_day_offset, self.loan.approve_day_offset]
        days += [r.day_offset for r in self.loan.repayments]
        if days != sorted(days):
            raise ValueError(f"{self.key}: submit, approve and repayment days must not go back")
        return self


class ScenarioFile(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, hide_input_in_errors=True)

    schema_version: int
    rewind_days: int = Field(ge=1, le=366)
    funding_source: FundingSource
    applications: list[ApplicationScenario]

    @model_validator(mode="after")
    def _within_rewind(self) -> Self:
        keys = [a.key for a in self.applications]
        if len(set(keys)) != len(keys):
            raise ValueError("application keys must be unique")
        earliest = min((a.submit_day_offset for a in self.applications), default=0)
        if -earliest > self.rewind_days:
            raise ValueError("an application is submitted before the rewound start date")
        return self


def load_scenarios(path: Path) -> ScenarioFile:
    return ScenarioFile.model_validate(json.loads(path.read_text(encoding="utf-8")))
