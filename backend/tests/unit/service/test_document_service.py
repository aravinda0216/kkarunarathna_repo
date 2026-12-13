"""E6-S1 AC1, AC4 (F120, F121, F125): applicant upload and the return from DOCS_PENDING."""

import logging

import pytest
from sqlalchemy.orm import Session

from src.repository.application_repository import ApplicationRepository
from src.repository.models.application import Application
from src.repository.models.document import Document
from src.service.application_state_service import ApplicationStateService
from src.service.audit_service import AuditService
from src.service.document_service import MAX_UPLOAD_BYTES, DocumentService
from src.types.enums import ApplicationState, AuditAction, DocumentStatus, Role
from src.types.errors import (
    ForbiddenError,
    InvalidStateTransitionError,
    NotFoundError,
    ValidationError,
)
from src.types.identity import Actor
from tests.factories.applications import make_application
from tests.factories.documents import (
    APPLICANT,
    OTHER_APPLICANT,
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


def test_upload_records_metadata_and_sets_uploaded(db: Session, service: DocumentService) -> None:
    application = make_application(db, state="MANUAL_REVIEW")
    document = make_checklist(db, application, [PENDING, PENDING])[0]
    result = _upload(service, application.id, document.id)
    assert (result.status, result.filename, result.size_bytes) == ("UPLOADED", "passport.pdf", 2048)
    assert result.content_type == "application/pdf"
    assert result.uploaded_at is not None
    assert application.state == "MANUAL_REVIEW"


def test_upload_audits_filename_and_size_only(db: Session, service: DocumentService) -> None:
    application = make_application(db, state="AUTO_APPROVED")
    document = make_checklist(db, application, [PENDING])[0]
    _upload(service, application.id, document.id)
    (entry,) = AuditService(db).query(action=AuditAction.DOCUMENT_UPLOADED)
    assert (entry.actor_id, entry.entity, entry.entity_id) == (
        APPLICANT.user_id,
        "document",
        document.id,
    )
    assert entry.policy_version == application.policy_version
    assert entry.changes == {
        "application_id": application.id,
        "filename": "passport.pdf",
        "size_bytes": 2048,
    }


def test_content_is_discarded_never_logged_or_audited(
    db: Session, service: DocumentService, caplog: pytest.LogCaptureFixture
) -> None:
    application = make_application(db, state="AUTO_APPROVED")
    document = make_checklist(db, application, [PENDING])[0]
    with caplog.at_level(logging.DEBUG):
        _upload(service, application.id, document.id)
    assert SECRET.decode() not in caplog.text
    assert "ABCDE1234F" not in caplog.text
    entry = AuditService(db).query(action=AuditAction.DOCUMENT_UPLOADED)[0]
    assert "ABCDE1234F" not in entry.model_dump_json()
    stored = [getattr(document, column.key) for column in Document.__table__.columns]
    assert "ABCDE1234F" not in " ".join(str(value) for value in stored)


def test_content_goes_to_the_store_port_and_nowhere_else(db: Session) -> None:
    received: list[tuple[str, str, bytes]] = []

    class RecordingStore:
        def store(self, application_id: str, document_type: str, content: bytes) -> str:
            received.append((application_id, document_type, content))
            return "ref"

    application = make_application(db, state="AUTO_APPROVED")
    document = make_checklist(db, application, [PENDING])[0]
    _upload(DocumentService(db, RecordingStore()), application.id, document.id)
    assert received == [(application.id, document.document_type, SECRET)]


def test_other_applicants_application_is_not_found(db: Session, service: DocumentService) -> None:
    application = make_application(db, state="AUTO_APPROVED")
    document = make_checklist(db, application, [PENDING])[0]
    with pytest.raises(NotFoundError):
        _upload(service, application.id, document.id, actor=OTHER_APPLICANT)
    assert document.status == "PENDING"


@pytest.mark.parametrize("role", [r for r in Role if r is not Role.APPLICANT])
def test_only_applicants_upload(db: Session, service: DocumentService, role: Role) -> None:
    application = make_application(db, state="AUTO_APPROVED")
    document = make_checklist(db, application, [PENDING])[0]
    actor = Actor(user_id=APPLICANT.user_id, role=role, display_name="Staff")
    with pytest.raises(ForbiddenError):
        _upload(service, application.id, document.id, actor=actor)


def test_unknown_application_and_document_are_not_found(
    db: Session, service: DocumentService
) -> None:
    application = make_application(db, state="AUTO_APPROVED")
    document = make_checklist(db, application, [PENDING])[0]
    with pytest.raises(NotFoundError):
        _upload(service, "APP-999999", document.id)
    with pytest.raises(NotFoundError):
        _upload(service, application.id, "DOC-999999")


def test_document_of_another_application_is_not_found(
    db: Session, service: DocumentService
) -> None:
    mine = make_application(db, state="AUTO_APPROVED")
    theirs = make_application(db, state="AUTO_APPROVED", applicant_id="u-applicant-2")
    foreign = make_checklist(db, theirs, [PENDING])[0]
    make_checklist(db, mine, [PENDING])
    with pytest.raises(NotFoundError):
        _upload(service, mine.id, foreign.id)


@pytest.mark.parametrize(
    ("overrides", "field"),
    [
        ({"content_type": "text/html"}, "content_type"),
        ({"content_type": "application/pdf; charset=x"}, "content_type"),
        ({"size_bytes": 0}, "size_bytes"),
        ({"size_bytes": MAX_UPLOAD_BYTES + 1}, "size_bytes"),
        ({"filename": "   "}, "filename"),
        ({"filename": "a" * 256}, "filename"),
    ],
)
def test_invalid_file_is_rejected_without_writes(
    db: Session, service: DocumentService, overrides: dict[str, object], field: str
) -> None:
    application = make_application(db, state="AUTO_APPROVED")
    document = make_checklist(db, application, [PENDING])[0]
    with pytest.raises(ValidationError) as caught:
        _upload(service, application.id, document.id, **overrides)  # type: ignore[arg-type]
    assert [e["field"] for e in caught.value.errors] == [field]
    assert document.status == "PENDING"
    assert AuditService(db).count() == 0


@pytest.mark.parametrize("size", [1, MAX_UPLOAD_BYTES])
@pytest.mark.parametrize("content_type", ["application/pdf", "image/jpeg", "image/png"])
def test_boundary_sizes_and_every_allowed_type_pass(
    db: Session, service: DocumentService, size: int, content_type: str
) -> None:
    application = make_application(db, state="AUTO_APPROVED")
    document = make_checklist(db, application, [PENDING])[0]
    result = _upload(
        service, application.id, document.id, size_bytes=size, content_type=content_type
    )
    assert (result.size_bytes, result.content_type) == (size, content_type)


@pytest.mark.parametrize("status", [UPLOADED, VERIFIED])
def test_only_pending_or_rejected_documents_accept_uploads(
    db: Session, service: DocumentService, status: DocumentStatus
) -> None:
    application = make_application(db, state="MANUAL_REVIEW")
    document = make_checklist(db, application, [status])[0]
    with pytest.raises(InvalidStateTransitionError):
        _upload(service, application.id, document.id)
    assert document.status == status.value


@pytest.mark.parametrize(
    "state",
    [
        s
        for s in ApplicationState
        if s
        not in {
            ApplicationState.AUTO_APPROVED,
            ApplicationState.MANUAL_REVIEW,
            ApplicationState.OVERRIDDEN,
            ApplicationState.DOCS_PENDING,
        }
    ],
)
def test_upload_is_refused_in_every_other_application_state(
    db: Session, service: DocumentService, state: ApplicationState
) -> None:
    application = make_application(db, state=state.value)
    document = make_checklist(db, application, [PENDING])[0]
    with pytest.raises(InvalidStateTransitionError):
        _upload(service, application.id, document.id)
    assert document.status == "PENDING"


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
    assert (application.state, application.resume_state) == ("OVERRIDDEN", None)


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
