"""UserView and ApplicantProfileView (api-contracts.schema.json). PAN/Aadhaar only masked."""

from datetime import date

from pydantic import BaseModel, ConfigDict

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
