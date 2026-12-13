"""Underwriting value objects produced by the rules engine (data-models.md section 5.3)."""

from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from src.types.enums import DecisionOutcome


class DecisionResult(BaseModel):
    """Automatic decision outcome with its reason codes (BR-06, BR-07)."""

    model_config = ConfigDict(frozen=True)

    outcome: DecisionOutcome
    reason_codes: list[str] = Field(min_length=1)


class BureauFlags(BaseModel):
    """Adverse bureau indicators derived by the bureau stub (data-models.md section 5.4)."""

    model_config = ConfigDict(frozen=True)

    prior_default: bool
    recent_delinquency: bool
    high_existing_emi: bool


class ScoreResult(BaseModel):
    """A credit score (300..900) and the inputs snapshot stored with it (data-models 3.10).

    `inputs` holds only derived values (age, band labels, flags, points): never a PAN,
    an Aadhaar number or the raw income.
    """

    model_config = ConfigDict(frozen=True)

    score: int = Field(strict=True, ge=300, le=900)
    inputs: dict[str, Any]
