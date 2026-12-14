"""EP-15..EP-17: submit an application and read applications (E5-S5).

Ownership and role-based redaction live in ApplicationQueryService; this router only adds
the role guards, the wire-format body and the POLICY_VIOLATION customer messages.
"""

from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from src.api.dependencies import get_session, page_params, require_roles
from src.api.error_handlers import error_response
from src.api.schemas.applications import SubmitApplicationRequest, policy_violation_details
from src.api.schemas.common import ErrorCode
from src.service.application_query_service import ApplicationQueryService
from src.service.application_service import ApplicationService
from src.service.policy_service import PolicyService
from src.types.enums import ApplicationState, Role
from src.types.errors import PolicyViolationError
from src.types.identity import Actor
from src.types.pagination import Page, PageParams
from src.types.policy_document import PolicyDocument
from src.types.views.application_views import ApplicationDetail, ApplicationSummary

router = APIRouter(prefix="/api/v1/applications", tags=["applications"])

_APPLICANT = require_roles(Role.APPLICANT)
_READERS = require_roles(Role.APPLICANT, Role.UNDERWRITER, Role.ADMIN)


def get_application_service(
    session: Annotated[Session, Depends(get_session)],
) -> ApplicationService:
    return ApplicationService(session)


def get_application_query_service(
    session: Annotated[Session, Depends(get_session)],
) -> ApplicationQueryService:
    return ApplicationQueryService(session)


def get_policy_service(session: Annotated[Session, Depends(get_session)]) -> PolicyService:
    return PolicyService(session)


Queries = Annotated[ApplicationQueryService, Depends(get_application_query_service)]
Reader = Annotated[Actor, Depends(_READERS)]


@router.post("", status_code=201, response_model=ApplicationDetail)
def submit_application(
    body: SubmitApplicationRequest,
    response: Response,
    service: Annotated[ApplicationService, Depends(get_application_service)],
    policies: Annotated[PolicyService, Depends(get_policy_service)],
    actor: Annotated[Actor, Depends(_APPLICANT)],
) -> ApplicationDetail | JSONResponse:
    try:
        detail = service.submit(actor, body.to_command())
    except PolicyViolationError as violation:
        return _policy_violation(violation, policies)
    response.headers["Location"] = f"{router.prefix}/{detail.id}"
    return detail


def _policy_violation(violation: PolicyViolationError, policies: PolicyService) -> JSONResponse:
    """The 422 envelope plus the active policy's customer messages (nothing was persisted)."""
    document = PolicyDocument.model_validate(policies.get_active().model_dump()["document"])
    details = policy_violation_details(document, violation.reason_codes)
    return error_response(422, ErrorCode.POLICY_VIOLATION, violation.message, details)


@router.get("")
def list_applications(
    actor: Reader,
    queries: Queries,
    params: Annotated[PageParams, Depends(page_params)],
    status: Annotated[list[ApplicationState] | None, Query()] = None,
    product: Annotated[str | None, Query()] = None,
) -> Page[ApplicationSummary]:
    return queries.list_applications(actor, status, product, params.limit, params.offset)


@router.get("/{application_id}")
def read_application(application_id: str, actor: Reader, queries: Queries) -> ApplicationDetail:
    return queries.get(application_id, actor)
