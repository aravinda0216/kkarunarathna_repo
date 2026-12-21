"""EP-18..EP-20: applicant upload and underwriter verify/reject of one document (E6-S2).

Upload content is read only to measure its size and handed to the service, which discards
it; it is never stored, logged or returned (G7).
"""

from typing import Annotated

from fastapi import APIRouter, Depends, File, UploadFile
from sqlalchemy.orm import Session

from src.api.dependencies import get_session, require_roles
from src.api.schemas.documents import DocumentActionResult, RejectDocumentRequest
from src.service.document_service import (
    MAX_UPLOAD_BYTES,
    DocumentService,
    get_application,
    get_document,
)
from src.service.underwriting_service import UnderwritingService
from src.types.enums import ApplicationState, Role
from src.types.errors import NotFoundError
from src.types.identity import Actor
from src.types.views.application_views import DocumentView

router = APIRouter(
    prefix="/api/v1/applications/{application_id}/documents/{document_id}", tags=["documents"]
)

DbSession = Annotated[Session, Depends(get_session)]
Owner = Annotated[Actor, Depends(require_roles(Role.APPLICANT))]
Underwriter = Annotated[Actor, Depends(require_roles(Role.UNDERWRITER))]


def _result(session: Session, document: DocumentView) -> DocumentActionResult:
    application = get_application(session, document.application_id)
    return DocumentActionResult.of(document, ApplicationState(application.state))


def _require_document_of(session: Session, application_id: str, document_id: str) -> None:
    """A document id that does not belong to the application is NOT_FOUND (api-contracts 3.7)."""
    if get_document(session, document_id).application_id != application_id:
        raise NotFoundError("Document not found")


# The multipart envelope adds a little to the 10 MiB file limit; anything larger than this is
# rejected from its Content-Length (or while streaming) before the form is parsed.
_UPLOAD_BODY_LIMIT = MAX_UPLOAD_BYTES + 64 * 1024


@router.post("/upload", max_body_size=_UPLOAD_BODY_LIMIT)
def upload_document(
    application_id: str,
    document_id: str,
    file: Annotated[UploadFile, File()],
    actor: Owner,
    session: DbSession,
) -> DocumentActionResult:
    # One byte past the limit is enough for the service to reject an oversized file.
    content = file.file.read(MAX_UPLOAD_BYTES + 1)
    document = DocumentService(session).upload(
        application_id,
        document_id,
        file.filename or "",
        len(content),
        content,
        content_type=file.content_type or "",
        actor=actor,
    )
    return _result(session, DocumentView.model_validate(document))


@router.post("/verify")
def verify_document(
    application_id: str, document_id: str, actor: Underwriter, session: DbSession
) -> DocumentActionResult:
    _require_document_of(session, application_id, document_id)
    document = UnderwritingService(session).verify(document_id, actor)
    return _result(session, DocumentView.model_validate(document))


@router.post("/reject")
def reject_document(
    application_id: str,
    document_id: str,
    body: RejectDocumentRequest,
    actor: Underwriter,
    session: DbSession,
) -> DocumentActionResult:
    _require_document_of(session, application_id, document_id)
    document = UnderwritingService(session).reject(document_id, body.reason, actor)
    return _result(session, DocumentView.model_validate(document))
