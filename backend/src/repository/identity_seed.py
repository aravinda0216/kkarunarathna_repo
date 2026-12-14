"""Loads users.json: the six seeded users and the two applicant profiles (E2-S1 AC1, AC2)."""

import json
from datetime import date, datetime
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from src.repository.models.identity import ApplicantProfile, User
from src.types.enums import Role
from src.types.identifiers import StrictAadhaar, StrictPan
from src.types.money import Money


class UserSeed(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    id: str = Field(min_length=1)
    display_name: str = Field(min_length=1, max_length=80)
    role: Role


class ApplicantProfileSeed(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, hide_input_in_errors=True)

    user_id: str = Field(min_length=1)
    full_name: str = Field(min_length=1)
    date_of_birth: date
    pan: StrictPan
    aadhaar: StrictAadhaar
    declared_monthly_income: Money = Field(gt=0)


class IdentitySeed(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, hide_input_in_errors=True)

    users: list[UserSeed]
    applicant_profiles: list[ApplicantProfileSeed]


def load_identity_seed(path: Path) -> IdentitySeed:
    """Parse and validate the seed file."""
    return IdentitySeed.model_validate(json.loads(path.read_text(encoding="utf-8")))


def seed_identity(session: Session, seed: IdentitySeed, created_at: datetime) -> None:
    """Insert the users, then their profiles. `created_at` comes from the caller's clock."""
    session.add_all(
        User(id=u.id, display_name=u.display_name, role=u.role.value, created_at=created_at)
        for u in seed.users
    )
    session.flush()
    session.add_all(
        ApplicantProfile(
            user_id=p.user_id,
            full_name=p.full_name,
            date_of_birth=p.date_of_birth,
            pan=p.pan.get_secret_value(),
            aadhaar=p.aadhaar.get_secret_value(),
            declared_monthly_income=p.declared_monthly_income,
        )
        for p in seed.applicant_profiles
    )
    session.flush()
