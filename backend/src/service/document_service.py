"""Applicant document upload and the return from DOCS_PENDING (E6-S1 AC1, AC4).

Only metadata is kept: the content goes to the `DocumentStorePort` and is dropped, and it
never reaches a log line or an audit entry (G7).
"""

from sqlalchemy import select
from sqlalchemy.orm import Session

from src.config.constants import ALLOWED_UPLOAD_CONTENT_TYPES
from src.repository.adapters.document_store_stub import DocumentStoreStub
from src.repository.application_repository import ApplicationRepository
from src.repository.document_repository import DocumentRepository
from src.repository.models.application import Application
from src.repository.models.document import Document
from src.service.application_state_service import ApplicationStateService
from src.service.audit_service import AuditService
from src.service.clock_service import ClockService
from src.types.enums import ApplicationState, AuditAction, DocumentStatus, Role
from src.types.errors import (
    ForbiddenError,
    InvalidStateTransitionError,
    NotFoundError,
    ValidationError,
)
from src.types.identity import Actor
from src.types.ports import DocumentStorePort

MAX_UPLOAD_BYTES = 10 * 1024 * 1024
MAX_FILENAME_LENGTH = 255
UPLOAD_STATES = frozenset(
    {
        ApplicationState.AUTO_APPROVED,
        ApplicationState.MANUAL_REVIEW,
        ApplicationState.OVERRIDDEN,
        ApplicationState.DOCS_PENDING,
    }
)
UPLOADABLE_STATUSES = frozenset({DocumentStatus.PENDING, DocumentStatus.REJECTED})
_ENTITY = "document"


def get_document(session: Session, document_id: str) -> Document:
    document = session.get(Document, document_id)
    if document is None:
        raise NotFoundError("Document not found")
    return document


def list_documents(session: Session, application_id: str) -> list[Document]:
    """The application's checklist in position order."""
    return list(
        session.scalars(
            select(Document)
            .where(Document.application_id == application_id)
            .order_by(Document.position)
        )
    )


def get_application(session: Session, application_id: str) -> Application:
    application = ApplicationRepository(session).get(application_id)
    if application is None:
        raise NotFoundError("Application not found")
    return application


def require_role(actor: Actor, role: Role) -> None:
    if actor.role is not role:
        raise ForbiddenError("Operation not permitted", required_roles=[role.value])


class DocumentService:
    def __init__(self, session: Session, store: DocumentStorePort | None = None) -> None:
        self._session = session
        self._store: DocumentStorePort = store if store is not None else DocumentStoreStub()
        self._documents = DocumentRepository(session)
        self._states = ApplicationStateService(session)
        self._audit = AuditService(session)
        self._clock = ClockService(session)

    def upload(
        self,
        application_id: str,
        document_id: str,
        filename: str,
        size_bytes: int,
        content: bytes,
        *,
        content_type: str,
        actor: Actor,
    ) -> Document:
        """Record the applicant's upload as UPLOADED; the content is discarded.

        Raises NotFoundError for an unknown application or document and for another
        applicant's application, ValidationError for a bad file, and
        InvalidStateTransitionError when the document or the application state does not allow
        an upload. When this clears the last REJECTED document of a DOCS_PENDING application,
        the application returns to the state it was in before DOCS_PENDING.
        """
        require_role(actor, Role.APPLICANT)
        application = get_application(self._session, application_id)
        if application.applicant_id != actor.user_id:
            raise NotFoundError("Application not found")
        document = get_document(self._session, document_id)
        if document.application_id != application.id:
            raise NotFoundError("Document not found")
        _validate_file(filename, content_type, size_bytes)
        _require_uploadable(application, document)
        self._store.store(application.id, document.document_type, content)
        self._record_upload(application, document, filename, content_type, size_bytes, actor)
        self._resume_when_resolved(application, actor)
        return document

    def _record_upload(
        self,
        application: Application,
        document: Document,
        filename: str,
        content_type: str,
        size_bytes: int,
        actor: Actor,
    ) -> None:
        stamp = self._clock.now_utc()
        self._documents.update_status(
            document.id,
            DocumentStatus.UPLOADED,
            filename=filename,
            size_bytes=size_bytes,
            uploaded_at=stamp,
        )
        document.content_type = content_type
        document.reviewed_by = None
        document.reviewed_at = None
        self._audit.record(
            actor.user_id,
            actor.role,
            AuditAction.DOCUMENT_UPLOADED,
            _ENTITY,
            document.id,
            f"Uploaded {document.document_type}",
            application.policy_version,
            changes={
                "application_id": application.id,
                "filename": filename,
                "size_bytes": size_bytes,
            },
        )

    def _resume_when_resolved(self, application: Application, actor: Actor) -> None:
        if application.state != ApplicationState.DOCS_PENDING:
            return
        documents = list_documents(self._session, application.id)
        if any(d.status == DocumentStatus.REJECTED for d in documents):
            return
        target = resume_state(application)
        self._states.transition(application, target, actor)
        application.resume_state = None


def resume_state(application: Application) -> ApplicationState:
    """The state stored on entering DOCS_PENDING (applications.resume_state)."""
    if application.resume_state is None:
        raise InvalidStateTransitionError("No state before DOCS_PENDING is recorded")
    return ApplicationState(application.resume_state)


def _validate_file(filename: str, content_type: str, size_bytes: int) -> None:
    problems: list[dict[str, str]] = []
    if not filename.strip() or len(filename) > MAX_FILENAME_LENGTH:
        problems.append({"field": "filename", "message": "Filename must be 1 to 255 characters"})
    if content_type not in ALLOWED_UPLOAD_CONTENT_TYPES:
        problems.append({"field": "content_type", "message": "Content type is not allowed"})
    if not 1 <= size_bytes <= MAX_UPLOAD_BYTES:
        problems.append({"field": "size_bytes", "message": "Size must be 1 byte to 10 MiB"})
    if problems:
        raise ValidationError("Invalid upload", errors=problems)


def _require_uploadable(application: Application, document: Document) -> None:
    if ApplicationState(application.state) not in UPLOAD_STATES:
        raise InvalidStateTransitionError(
            f"Documents cannot be uploaded while the application is {application.state}"
        )
    if DocumentStatus(document.status) not in UPLOADABLE_STATUSES:
        raise InvalidStateTransitionError(f"Document is already {document.status}")
