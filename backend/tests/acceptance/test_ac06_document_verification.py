"""AC-06 (E6-S1): the document journey from upload to verification, re-upload or rejection."""

import pytest
from sqlalchemy.orm import Session

from src.repository.decision_repository import DecisionRepository
from src.service.audit_service import AuditService
from src.service.document_service import DocumentService, list_documents
from src.service.underwriting_service import UnderwritingService
from src.types.enums import AuditAction, DocumentStatus
from tests.factories.applications import make_application
from tests.factories.documents import APPLICANT, UNDERWRITER, make_checklist, seed_world

pytestmark = pytest.mark.ac("AC-06")

UNDERWRITER_ACTIONS = {
    AuditAction.DOCUMENT_VERIFIED,
    AuditAction.DOCUMENT_REJECTED,
    AuditAction.REUPLOAD_REQUESTED,
    AuditAction.APPLICATION_REJECTED,
}


@pytest.fixture
def db(session: Session) -> Session:
    seed_world(session)
    return session


def _upload_all(db: Session, application_id: str, only_rejected: bool = False) -> None:
    for document in list_documents(db, application_id):
        if only_rejected and document.status != DocumentStatus.REJECTED:
            continue
        DocumentService(db).upload(
            application_id,
            document.id,
            f"{document.document_type.lower()}.pdf",
            4096,
            b"%PDF-1.7 body",
            content_type="application/pdf",
            actor=APPLICANT,
        )


def _underwriter_entries(db: Session) -> list[tuple[str, int | None, AuditAction]]:
    return [
        (e.actor_id, e.policy_version, e.action)
        for e in AuditService(db).query(limit=200)
        if e.action in UNDERWRITER_ACTIONS
    ]


def test_rejected_document_is_reuploaded_then_every_document_verified(db: Session) -> None:
    application = make_application(db, state="MANUAL_REVIEW")
    make_checklist(db, application, [DocumentStatus.PENDING] * 3)
    underwriting = UnderwritingService(db)
    _upload_all(db, application.id)
    first, second, third = list_documents(db, application.id)
    underwriting.verify(first.id, UNDERWRITER)
    underwriting.reject(second.id, "Address proof is blurred", UNDERWRITER)
    underwriting.verify(third.id, UNDERWRITER)
    assert application.state == "MANUAL_REVIEW"
    underwriting.request_reupload(application.id, UNDERWRITER)
    assert application.state == "DOCS_PENDING"
    _upload_all(db, application.id, only_rejected=True)
    assert application.state == "MANUAL_REVIEW"
    underwriting.verify(second.id, UNDERWRITER)
    assert application.state == "DOCS_VERIFIED"
    entries = _underwriter_entries(db)
    assert len(entries) == 5
    assert {(actor, version) for actor, version, _ in entries} == {
        (UNDERWRITER.user_id, application.policy_version)
    }


def test_application_is_rejected_after_a_failed_document(db: Session) -> None:
    application = make_application(db, state="AUTO_APPROVED")
    make_checklist(db, application, [DocumentStatus.PENDING] * 2)
    underwriting = UnderwritingService(db)
    _upload_all(db, application.id)
    first, _ = list_documents(db, application.id)
    underwriting.reject(first.id, "Forged stamp", UNDERWRITER)
    underwriting.reject_application(application.id, "R-DOC-01", "Document forged", UNDERWRITER)
    assert application.state == "REJECTED"
    (decision,) = DecisionRepository(db).list_for_application(application.id)
    assert (decision.outcome, decision.decided_by, decision.reason_codes) == (
        "REJECT",
        UNDERWRITER.user_id,
        ["R-DOC-01"],
    )
    actions = [action for _, _, action in _underwriter_entries(db)]
    assert sorted(actions) == sorted(
        [AuditAction.DOCUMENT_REJECTED, AuditAction.APPLICATION_REJECTED]
    )
