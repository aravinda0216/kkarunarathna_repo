"""Underwriting value objects produced by the rules engine (data-models.md section 5.3)."""

from pydantic import BaseModel, ConfigDict, Field

from src.types.enums import DecisionOutcome


class DecisionResult(BaseModel):
    """Automatic decision outcome with its reason codes (BR-06, BR-07)."""

    model_config = ConfigDict(frozen=True)

    outcome: DecisionOutcome
    reason_codes: list[str] = Field(min_length=1)
