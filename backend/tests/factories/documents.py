"""Fixtures for the document flow: actors, a pinned policy with reason codes, checklists."""

from datetime import date
from typing import Any

from sqlalchemy import text
from sqlalchemy.orm import Session

from src.repository.document_repository import DocumentRepository
from src.repository.models.application import Application
from src.repository.models.document import Document
from src.service.application_state_service import ApplicationStateService
from src.service.clock_service import ClockService
from src.types.enums import ApplicationState, DocumentStatus, Role
from src.types.identity import Actor
from tests.factories.applications import NOW, STAMP, make_application
from tests.factories.policy import policy_row, seed_policy_dict

APPLICANT = Actor(user_id="u-applicant-1", role=Role.APPLICANT, display_name="Asha Nair")
OTHER_APPLICANT = Actor(user_id="u-applicant-2", role=Role.APPLICANT, display_name="Rohan Mehta")
UNDERWRITER = Actor(user_id="u-underwriter", role=Role.UNDERWRITER, display_name="Vikram Rao")
DOCUMENT_TYPES = ["ID_PROOF", "ADDRESS_PROOF", "SALARY_SLIPS_3M"]
REVIEW_STATES = ("AUTO_APPROVED", "MANUAL_REVIEW", "OVERRIDDEN")
BUSINESS_DATE = date(2026, 12, 12)


_USERS = (
    ("u-applicant-1", "APPLICANT"),
    ("u-applicant-2", "APPLICANT"),
    ("u-operations", "OPERATIONS"),
    ("u-underwriter", "UNDERWRITER"),
)


def seed_world(session: Session) -> None:
    """Users, the business date and ACTIVE policy v1 holding the real seed document."""
    for user_id, role in _USERS:
        session.execute(
            text("INSERT INTO users (id, display_name, role, created_at) VALUES (:i, :i, :r, :n)"),
            {"i": user_id, "r": role, "n": STAMP},
        )
    session.add(policy_row(1, "ACTIVE", document=seed_policy_dict(), published_by="system"))
    session.flush()
    ClockService(session).initialise(BUSINESS_DATE)


def add_old_policy_without_reason_code(session: Session, version: int, code: str) -> None:
    """A SUPERSEDED policy version whose document lacks `code` (v1 stays ACTIVE)."""
    document: dict[str, Any] = seed_policy_dict()
    document["reason_codes"] = [r for r in document["reason_codes"] if r["code"] != code]
    session.add(policy_row(version, "SUPERSEDED", document=document, published_by="system"))
    session.flush()


def make_checklist(
    session: Session, application: Application, statuses: list[DocumentStatus]
) -> list[Document]:
    """One document per status, in order, each stamped as an applicant upload would be."""
    repository = DocumentRepository(session)
    documents = repository.create_checklist(application.id, DOCUMENT_TYPES[: len(statuses)], NOW)
    for document, status in zip(documents, statuses, strict=True):
        if status is DocumentStatus.PENDING:
            continue
        reason = "Blurred scan" if status is DocumentStatus.REJECTED else None
        repository.update_status(
            document.id,
            status,
            reason,
            filename=f"{document.document_type}.pdf",
            size_bytes=2048,
            uploaded_at=NOW,
        )
    return documents


def make_docs_pending(
    session: Session, resume: ApplicationState, statuses: list[DocumentStatus], **overrides: Any
) -> tuple[Application, list[Document]]:
    """An application moved from `resume` to DOCS_PENDING through the state service."""
    application = make_application(session, state=resume.value, **overrides)
    documents = make_checklist(session, application, statuses)
    ApplicationStateService(session).transition(
        application, ApplicationState.DOCS_PENDING, UNDERWRITER
    )
    application.resume_state = resume.value
    return application, documents
