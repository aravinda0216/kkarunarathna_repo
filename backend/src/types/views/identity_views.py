"""UserView and ApplicantProfileView (api-contracts.schema.json). PAN/Aadhaar only masked."""

from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from src.types.enums import Role
from src.types.money import Money


class UserView(BaseModel):
    model_config = ConfigDict(frozen=True, from_attributes=True)

    id: str
    display_name: str
    role: Role


class ApplicantProfileView(BaseModel):
    model_config = ConfigDict(frozen=True, from_attributes=True)

    full_name: str
    date_of_birth: date
    declared_monthly_income: Money
    pan_masked: str
    aadhaar_masked: str


class SignInResponse(BaseModel):
    """EP-03 response: the raw token is shown exactly once and never stored or logged."""

    model_config = ConfigDict(frozen=True)

    token: str = Field(min_length=32)
    token_type: Literal["Bearer"]
    user: UserView


class MeView(BaseModel):
    """EP-05 response: the signed-in user plus the masked profile (applicants only)."""

    model_config = ConfigDict(frozen=True)

    id: str
    display_name: str
    role: Role
    profile: ApplicantProfileView | None
