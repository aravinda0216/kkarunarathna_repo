"""World for admin-service tests: users, the seed policy as version 1 and the business date."""

from datetime import date, datetime

from sqlalchemy import text
from sqlalchemy.orm import Session

from src.repository.policy_seed import build_version_row
from src.service.clock_service import ClockService
from src.types.enums import PolicySource, PolicyStatus, Role
from src.types.identity import Actor
from src.types.policy_document import PolicyDocument
from tests.factories.policy import seed_policy_dict

BUSINESS_DATE = date(2026, 12, 12)
PUBLISHED_AT = datetime(2026, 12, 12, 9, 0, 0)
ADMIN = Actor(user_id="u-admin", role=Role.ADMIN, display_name="Ananya Admin")
_USERS = (
    ("u-applicant-1", "Priya Sharma", "APPLICANT"),
    ("u-applicant-2", "Rahul Verma", "APPLICANT"),
    ("u-admin", "Ananya Admin", "ADMIN"),
    ("u-policy-manager", "Pooja Policy", "POLICY_MANAGER"),
)


def seed_admin_world(session: Session) -> None:
    for user_id, name, role in _USERS:
        session.execute(
            text("INSERT INTO users (id, display_name, role, created_at) VALUES (:i, :n, :r, :t)"),
            {"i": user_id, "n": name, "r": role, "t": PUBLISHED_AT.isoformat(sep=" ")},
        )
    session.add(
        build_version_row(
            PolicyDocument.model_validate(seed_policy_dict()),
            version=1,
            status=PolicyStatus.ACTIVE,
            published_by="u-policy-manager",
            published_at=PUBLISHED_AT,
            change_note="seed",
            source=PolicySource.SEED,
        )
    )
    session.flush()
    ClockService(session).initialise(BUSINESS_DATE)
