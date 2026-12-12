"""Test data factories for applications, decisions and their prerequisites (raw SQL for FKs)."""

from datetime import date, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import text
from sqlalchemy.orm import Session

from src.repository.ids import IdSequenceRepository
from src.repository.models.application import Application
from src.repository.models.decision import Decision

NOW = datetime(2026, 12, 12, 10, 15, 2)
TODAY = date(2026, 12, 12)
STAMP = NOW.isoformat(sep=" ")  # raw SQL parameters: sqlite3 has no datetime adapter


def seed_prerequisites(session: Session) -> None:
    """Two applicants, an operator and policy version 1: the rows other tables point at."""
    for user_id, role in (
        ("u-applicant-1", "APPLICANT"),
        ("u-applicant-2", "APPLICANT"),
        ("u-operations", "OPERATIONS"),
        ("u-underwriter", "UNDERWRITER"),
    ):
        session.execute(
            text("INSERT INTO users (id, display_name, role, created_at) VALUES (:i, :i, :r, :n)"),
            {"i": user_id, "r": role, "n": STAMP},
        )
    session.execute(
        text(
            "INSERT INTO policy_versions (version, status, schema_version, document, "
            "document_sha256, published_by, published_at, change_note, source) VALUES "
            "(1, 'ACTIVE', 1, '{}', 'x', 'system', :n, 'seed', 'SEED')"
        ),
        {"n": STAMP},
    )
    session.flush()


def next_id(session: Session, prefix: str) -> str:
    return IdSequenceRepository(session).next_id(prefix)


def make_application(session: Session, **overrides: Any) -> Application:
    values: dict[str, Any] = {
        "id": next_id(session, "APP"),
        "applicant_id": "u-applicant-1",
        "product_code": "PERSONAL",
        "product_name": "Personal Loan",
        "policy_version": 1,
        "amount": Decimal("500000.00"),
        "tenure_months": 36,
        "declared_monthly_income": Decimal("120000.00"),
        "date_of_birth": date(1986, 3, 1),
        "age_at_submission": 40,
        "pan_masked": "XXXXX0002X",
        "aadhaar_masked": "XXXX XXXX 0101",
        "pan_sha256": "5e" * 32,
        "state": "AUTO_APPROVED",
        "resume_state": None,
        "submitted_business_date": TODAY,
        "created_at": NOW,
        "updated_at": NOW,
    }
    values.update(overrides)
    application = Application(**values)
    session.add(application)
    session.flush()
    return application


def make_decision(
    session: Session, application_id: str, outcome: str, **overrides: Any
) -> Decision:
    values: dict[str, Any] = {
        "id": next_id(session, "DEC"),
        "application_id": application_id,
        "outcome": outcome,
        "reason_codes": ["A-OK-01"],
        "policy_version": 1,
        "decided_by": "SYSTEM",
        "decided_by_role": None,
        "comment": None,
        "decided_at": NOW,
        "business_date": TODAY,
    }
    values.update(overrides)
    return Decision(**values)
