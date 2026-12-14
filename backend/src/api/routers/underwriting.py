"""EP-21..EP-23: the underwriting queue, request re-upload and reject an application (E6-S2).

Both actions delegate unchanged to the E6-S1 UnderwritingService, including which states
they accept (open spec question on leaving DOCS_PENDING is not decided here).
"""

from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from src.api.dependencies import get_session, page_params, require_roles
from src.api.schemas.underwriting import (
    ApplicationStateResult,
    RejectApplicationRequest,
    RequestReuploadRequest,
)
from src.service.underwriting_service import UnderwritingService
from src.types.enums import ApplicationState, Role
from src.types.identity import Actor
from src.types.pagination import Page, PageParams
from src.types.views.application_views import ApplicationSummary

router = APIRouter(prefix="/api/v1", tags=["underwriting"])

QueueReader = Annotated[Actor, Depends(require_roles(Role.UNDERWRITER, Role.ADMIN))]
Underwriter = Annotated[Actor, Depends(require_roles(Role.UNDERWRITER))]


def get_underwriting_service(
    session: Annotated[Session, Depends(get_session)],
) -> UnderwritingService:
    return UnderwritingService(session)


Service = Annotated[UnderwritingService, Depends(get_underwriting_service)]


def _state_result(application_id: str, state: str) -> ApplicationStateResult:
    """Neither action can follow loan creation (EP-24), so there is never a loan id yet."""
    return ApplicationStateResult(id=application_id, state=ApplicationState(state), loan_id=None)


@router.get("/underwriting/queue")
def read_queue(
    actor: QueueReader,
    params: Annotated[PageParams, Depends(page_params)],
    service: Service,
    status: Annotated[list[ApplicationState] | None, Query()] = None,
) -> Page[ApplicationSummary]:
    return service.queue(actor, status, limit=params.limit, offset=params.offset)


@router.post("/applications/{application_id}/request-reupload")
def request_reupload(
    application_id: str,
    service: Service,
    actor: Underwriter,
    body: RequestReuploadRequest | None = None,
) -> ApplicationStateResult:
    comment = body.comment if body is not None else None
    application = service.request_reupload(application_id, actor, comment)
    return _state_result(application.id, application.state)


@router.post("/applications/{application_id}/reject")
def reject_application(
    application_id: str, body: RejectApplicationRequest, service: Service, actor: Underwriter
) -> ApplicationStateResult:
    application = service.reject_application(application_id, body.reason_code, body.comment, actor)
    return _state_result(application.id, application.state)
