"""Intake fixtures: seeded users, policy version 1 from the seed document, a business date."""

from datetime import date
from decimal import Decimal
from typing import Any

from sqlalchemy import text
from sqlalchemy.orm import Session

from src.repository.policy_seed import build_version_row
from src.repository.policy_version_repository import PolicyVersionRepository
from src.service.clock_service import ClockService
from src.types.enums import PolicySource, PolicyStatus, Role
from src.types.identity import Actor
from src.types.money import Money
from src.types.policy_document import PolicyDocument
from src.types.views.application_views import SubmitApplicationCommand
from tests.factories.applications import NOW, STAMP
from tests.factories.policy import seed_policy_dict

BUSINESS_DATE = date(2026, 12, 12)
APPLICANT = Actor(user_id="u-applicant-1", role=Role.APPLICANT, display_name="Asha Verma")
OTHER_APPLICANT = Actor(user_id="u-applicant-2", role=Role.APPLICANT, display_name="Rohan Mehta")
UNDERWRITER = Actor(user_id="u-underwriter", role=Role.UNDERWRITER, display_name="Vikram Rao")
ADMIN = Actor(user_id="u-admin", role=Role.ADMIN, display_name="Arjun Kapoor")
OPERATIONS = Actor(user_id="u-operations", role=Role.OPERATIONS, display_name="Meera Iyer")
POLICY_MANAGER = Actor(
    user_id="u-policy-manager", role=Role.POLICY_MANAGER, display_name="Priya Nair"
)
_STAFF = (APPLICANT, OTHER_APPLICANT, UNDERWRITER, ADMIN, OPERATIONS, POLICY_MANAGER)


def seed_intake(session: Session) -> None:
    """Users, the business date and ACTIVE policy version 1 (the v1 seed document)."""
    for user in _STAFF:
        session.execute(
            text("INSERT INTO users (id, display_name, role, created_at) VALUES (:i, :n, :r, :t)"),
            {"i": user.user_id, "n": user.display_name, "r": user.role.value, "t": STAMP},
        )
    ClockService(session).initialise(BUSINESS_DATE)
    PolicyVersionRepository(session).add(
        build_version_row(
            PolicyDocument.model_validate(seed_policy_dict()),
            version=1,
            status=PolicyStatus.ACTIVE,
            published_by="system",
            published_at=NOW,
            change_note="seed",
            source=PolicySource.SEED,
        )
    )


def command(**overrides: Any) -> SubmitApplicationCommand:
    """A PERSONAL loan request an applicant born 1986-03-01 would make (age 40)."""
    values: dict[str, Any] = {
        "product_code": "PERSONAL",
        "amount": Money("500000.00"),
        "tenure_months": 36,
        "declared_monthly_income": Money("120000.00"),
        "date_of_birth": date(1986, 3, 1),
        "pan": "TRLPA0002K",
        "aadhaar": "800000000101",
    }
    values.update(overrides)
    return SubmitApplicationCommand(**values)


def table_counts(session: Session) -> dict[str, int]:
    """Row counts of every intake table, for before/after comparisons."""
    tables = ("applications", "decisions", "credit_scores", "bureau_reports", "documents")
    return {
        table: int(session.execute(text(f"SELECT COUNT(*) FROM {table}")).scalar_one())
        for table in tables
    }


MIN_INCOME = Decimal("25000.00")
