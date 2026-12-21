"""E8-S4 API test data: scheduled loans written into the running app's database.

The `client` fixture has already seeded users and policy version 1, so these helpers only
add the loan, its application and schedule, then commit so the HTTP routes can see them.
"""

from datetime import date
from decimal import Decimal

from sqlalchemy import text

from src.repository import database
from src.service.clock_service import ClockService
from tests.factories.loans import make_scheduled_loan

AUDITED_TABLES = (
    "loans",
    "disbursements",
    "repayments",
    "instalment_payments",
    "application_state_history",
    "audit_log",
)
OPERATOR_ID = "u-operations"
OWNER_ID = "u-applicant-1"
OTHER_APPLICANT_ID = "u-applicant-2"
ROLE_USERS = {
    "APPLICANT": OWNER_ID,
    "POLICY_MANAGER": "u-policy-manager",
    "UNDERWRITER": "u-underwriter",
    "OPERATIONS": OPERATOR_ID,
    "ADMIN": "u-admin",
}


def create_loan(
    state: str = "APPROVED",
    *,
    applicant_id: str = OWNER_ID,
    approved_on: date | None = None,
    amount: Decimal = Decimal("100000.00"),
    months: int = 12,
) -> str:
    """A 12% scheduled loan whose application is in the matching state; returns the loan id."""
    with database.SessionLocal() as session:
        approved = approved_on or ClockService(session).today()
        loan, _ = make_scheduled_loan(
            session,
            amount=amount,
            months=months,
            approved_on=approved,
            state=state,
            applicant_id=applicant_id,
        )
        session.execute(
            text(
                "UPDATE applications SET state = :state, applicant_id = :applicant WHERE id = :id"
            ),
            {"state": state, "applicant": applicant_id, "id": loan.application_id},
        )
        session.commit()
        return loan.id


def row_counts() -> dict[str, int]:
    with database.SessionLocal() as session:
        return {
            table: int(session.execute(text(f"SELECT COUNT(*) FROM {table}")).scalar_one())
            for table in AUDITED_TABLES
        }


def audit_rows(action: str) -> list[dict[str, object]]:
    with database.SessionLocal() as session:
        rows = session.execute(
            text(
                "SELECT actor_id, actor_role, entity, entity_id, summary, changes "
                "FROM audit_log WHERE action = :action ORDER BY id"
            ),
            {"action": action},
        )
        return [dict(row._mapping) for row in rows]


def business_date() -> date:
    with database.SessionLocal() as session:
        return ClockService(session).today()
