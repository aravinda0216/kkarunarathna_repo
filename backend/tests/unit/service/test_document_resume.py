"""E6-S1 AC4 (F125): re-upload returns the application from DOCS_PENDING."""

import pytest
from sqlalchemy.orm import Session

from src.repository.application_repository import ApplicationRepository
from src.repository.models.application import Application
from src.repository.models.document import Document
from src.service.application_state_service import ApplicationStateService
from src.service.document_service import DocumentService
from src.types.enums import ApplicationState, DocumentStatus
from src.types.errors import (
    InvalidStateTransitionError,
)
from src.types.identity import Actor
from tests.factories.applications import make_application
from tests.factories.documents import (
    APPLICANT,
    REVIEW_STATES,
    UNDERWRITER,
    make_checklist,
    make_docs_pending,
    seed_world,
)

PENDING = DocumentStatus.PENDING
REJECTED = DocumentStatus.REJECTED
UPLOADED = DocumentStatus.UPLOADED
VERIFIED = DocumentStatus.VERIFIED
SECRET = b"%PDF-1.7 PAN ABCDE1234F salary 120000"


@pytest.fixture
def db(session: Session) -> Session:
    seed_world(session)
    return session


@pytest.fixture
def service(db: Session) -> DocumentService:
    return DocumentService(db)


def _upload(
    service: DocumentService,
    application_id: str,
    document_id: str,
    actor: Actor = APPLICANT,
    filename: str = "passport.pdf",
    size_bytes: int = 2048,
    content_type: str = "application/pdf",
) -> Document:
    return service.upload(
        application_id,
        document_id,
        filename,
        size_bytes,
        SECRET,
        content_type=content_type,
        actor=actor,
    )


@pytest.mark.parametrize("resume", [ApplicationState[s] for s in REVIEW_STATES])
def test_reuploading_every_rejected_document_restores_the_previous_state(
    db: Session, service: DocumentService, resume: ApplicationState
) -> None:
    application, documents = make_docs_pending(db, resume, [VERIFIED, REJECTED, REJECTED])
    _upload(service, application.id, documents[1].id)
    assert application.state == "DOCS_PENDING"
    _upload(service, application.id, documents[2].id)
    assert application.state == resume.value
    assert application.resume_state is None
    assert [d.status for d in documents] == ["VERIFIED", "UPLOADED", "UPLOADED"]
    assert documents[1].rejection_reason is None
    history = ApplicationRepository(db).list_history(application.id)
    assert (history[-1].from_state, history[-1].to_state) == ("DOCS_PENDING", resume.value)
    assert history[-1].actor_id == APPLICANT.user_id


def _second_round_via_manual_review(db: Session, application: Application) -> None:
    """AUTO_APPROVED -> DOCS_PENDING -> MANUAL_REVIEW -> DOCS_PENDING, through the state service."""
    states = ApplicationStateService(db)
    states.transition(application, ApplicationState.DOCS_PENDING, UNDERWRITER)
    states.transition(application, ApplicationState.MANUAL_REVIEW, UNDERWRITER)
    states.transition(application, ApplicationState.DOCS_PENDING, UNDERWRITER)
    application.resume_state = ApplicationState.MANUAL_REVIEW.value


def test_latest_docs_pending_entry_decides_the_state_to_return_to(
    db: Session, service: DocumentService
) -> None:
    application, documents = make_docs_pending(
        db, ApplicationState.AUTO_APPROVED, [UPLOADED, REJECTED]
    )
    _upload(service, application.id, documents[1].id)
    assert application.state == "AUTO_APPROVED"
    _second_round_via_manual_review(db, application)
    documents[1].status = "REJECTED"
    _upload(service, application.id, documents[1].id)
    assert application.state == "MANUAL_REVIEW"


def test_stored_resume_state_decides_the_state_to_return_to(
    db: Session, service: DocumentService
) -> None:
    """data-models 3.x: applications.resume_state is the state to return to, not the history."""
    application, documents = make_docs_pending(db, ApplicationState.AUTO_APPROVED, [REJECTED])
    application.resume_state = ApplicationState.OVERRIDDEN.value
    _upload(service, application.id, documents[0].id)
    assert application.state == "OVERRIDDEN"
    assert application.resume_state is None


def test_reupload_outside_docs_pending_keeps_the_state(
    db: Session, service: DocumentService
) -> None:
    application = make_application(db, state="MANUAL_REVIEW")
    document = make_checklist(db, application, [REJECTED])[0]
    _upload(service, application.id, document.id)
    assert (application.state, document.status) == ("MANUAL_REVIEW", "UPLOADED")


def test_docs_pending_without_recorded_origin_cannot_resume(
    db: Session, service: DocumentService
) -> None:
    application = make_application(db, state="DOCS_PENDING")
    document = make_checklist(db, application, [REJECTED])[0]
    with pytest.raises(InvalidStateTransitionError):
        _upload(service, application.id, document.id)
