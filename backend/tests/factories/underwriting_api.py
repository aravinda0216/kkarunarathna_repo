"""E6-S2 API test data: real submissions written into the running app's database.

Use only inside the `client` fixture: startup seeds the users and policy version 1 these
helpers rely on, and `database.SessionLocal` is bound to the app's in-memory engine.
"""

from typing import Any

from sqlalchemy import text

from src.repository import database
from src.repository.application_repository import ApplicationRepository
from src.repository.document_repository import DocumentRepository
from src.service.application_service import ApplicationService
from src.types.enums import ApplicationState, DocumentStatus, Role
from src.types.identity import Actor
from src.types.views.application_views import ApplicationDetail
from tests.factories.intake import command
from tests.factories.policy import seed_policy_dict

USER_BY_ROLE = {
    Role.APPLICANT: "u-applicant-1",
    Role.POLICY_MANAGER: "u-policy-manager",
    Role.UNDERWRITER: "u-underwriter",
    Role.OPERATIONS: "u-operations",
    Role.ADMIN: "u-admin",
}
OWNER = "u-applicant-1"
OTHER_APPLICANT = "u-applicant-2"
PDF = b"%PDF-1.4\n" + b"ZQXJ-salary-credit-line-" * 42 + b"%%EOF"
PERSONAL_MAX_TENURE: int = next(
    p["max_tenure_months"] for p in seed_policy_dict()["products"] if p["code"] == "PERSONAL"
)
MISSING_APPLICATION = "APP-999999"
MISSING_DOCUMENT = "DOC-999999"


def submit(
    applicant_id: str = OWNER, pan: str = "TRLPA0004K", **overrides: Any
) -> ApplicationDetail:
    """A PERSONAL application submitted through ApplicationService and committed."""
    actor = Actor(user_id=applicant_id, role=Role.APPLICANT, display_name=applicant_id)
    with database.SessionLocal() as session:
        detail = ApplicationService(session).submit(actor, command(pan=pan, **overrides))
        session.commit()
    return detail


def set_state(application_id: str, state: ApplicationState) -> None:
    """Put an application straight into `state` (states no group G route can reach)."""
    with database.SessionLocal() as session:
        application = ApplicationRepository(session).get(application_id)
        assert application is not None
        application.state = state.value
        session.commit()


def set_document_status(document_id: str, status: DocumentStatus) -> None:
    with database.SessionLocal() as session:
        reason = "Blurred scan" if status is DocumentStatus.REJECTED else None
        DocumentRepository(session).update_status(document_id, status, reason)
        session.commit()


def application_state(application_id: str) -> str:
    with database.SessionLocal() as session:
        application = ApplicationRepository(session).get(application_id)
        assert application is not None
        return application.state


def audit_rows(action: str) -> list[dict[str, Any]]:
    """Audit rows of one action, oldest first, as plain dicts."""
    with database.SessionLocal() as session:
        rows = session.execute(
            text("SELECT * FROM audit_log WHERE action = :a ORDER BY id"), {"a": action}
        )
        return [dict(row._mapping) for row in rows]


def table_counts() -> dict[str, int]:
    """Row counts of the tables an underwriting action may write."""
    tables = ("audit_log", "decisions", "application_state_history")
    with database.SessionLocal() as session:
        return {
            table: int(session.execute(text(f"SELECT COUNT(*) FROM {table}")).scalar_one())
            for table in tables
        }


def pdf_file(
    content: bytes = PDF, filename: str = "salary-slip.pdf", content_type: str = "application/pdf"
) -> dict[str, tuple[str, bytes, str]]:
    """The `files=` argument of a TestClient multipart upload."""
    return {"file": (filename, content, content_type)}


def document_path(application_id: str, document_id: str, action: str) -> str:
    return f"/api/v1/applications/{application_id}/documents/{document_id}/{action}"
