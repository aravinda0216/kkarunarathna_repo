"""Fixtures for loan approval (E7-S3): DOCS_VERIFIED applications, row counts, rate changes."""

from decimal import Decimal
from typing import Any

from sqlalchemy import text
from sqlalchemy.orm import Session

from src.repository.models.application import Application
from src.service.policy_service import PolicyService
from src.types.enums import DocumentStatus, Role
from src.types.identity import Actor
from tests.factories.applications import make_application
from tests.factories.documents import DOCUMENT_TYPES, make_checklist
from tests.factories.policy import seed_policy_dict

POLICY_MANAGER = Actor(user_id="u-policy-manager", role=Role.POLICY_MANAGER, display_name="Meera")
WRITE_TABLES = (
    "applications",
    "application_state_history",
    "loans",
    "instalments",
    "decisions",
    "audit_log",
)


def make_docs_verified(session: Session, **overrides: Any) -> Application:
    """An application in DOCS_VERIFIED whose whole checklist is VERIFIED."""
    application = make_application(session, state="DOCS_VERIFIED", **overrides)
    make_checklist(session, application, [DocumentStatus.VERIFIED] * len(DOCUMENT_TYPES))
    return application


def row_counts(session: Session) -> dict[str, int]:
    """Row count of every table approval may write to."""
    session.flush()
    return {
        table: session.execute(text(f"SELECT COUNT(*) FROM {table}")).scalar_one()
        for table in WRITE_TABLES
    }


def seed_products() -> list[dict[str, Any]]:
    """The products of the v1 seed policy, as plain JSON."""
    products: list[dict[str, Any]] = seed_policy_dict()["products"]
    return products


def publish_rate(session: Session, product_code: str, rate: Decimal) -> int:
    """Publish a newer ACTIVE version where `product_code` has `rate`; returns its version."""
    document = seed_policy_dict()
    for product in document["products"]:
        if product["code"] == product_code:
            product["annual_rate"] = str(rate)
    detail = PolicyService(session).publish(document, "Rate change", POLICY_MANAGER)
    version: int = detail.model_dump()["version"]
    return version
