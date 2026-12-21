"""EP-32..EP-35: admin application oversight, override, portfolio and audit log (E10-S3).

Every operation is ADMIN only (api-contracts.md 3.11); the services re-check the role.
"""

from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from src.api.dependencies import get_session, page_params, require_roles
from src.api.schemas.admin import OverrideRequest
from src.service.admin_service import AdminService
from src.service.portfolio_service import PortfolioService
from src.types.enums import ApplicationState, AuditAction, Role
from src.types.identity import Actor
from src.types.pagination import Page, PageParams
from src.types.views.application_views import ApplicationSummary, OverrideResult
from src.types.views.audit_views import AuditEntryView
from src.types.views.operations_views import PortfolioView

router = APIRouter(prefix="/api/v1/admin", tags=["admin"])

Admin = Annotated[Actor, Depends(require_roles(Role.ADMIN))]
Paging = Annotated[PageParams, Depends(page_params)]


def get_admin_service(session: Annotated[Session, Depends(get_session)]) -> AdminService:
    return AdminService(session)


def get_portfolio_service(session: Annotated[Session, Depends(get_session)]) -> PortfolioService:
    return PortfolioService(session)


@router.get("/applications")
def list_applications(
    admin: Admin,
    params: Paging,
    service: Annotated[AdminService, Depends(get_admin_service)],
    status: Annotated[list[ApplicationState] | None, Query()] = None,
    product: str | None = None,
) -> Page[ApplicationSummary]:
    return service.list_applications(admin, status, product, params)


@router.post("/applications/{application_id}/override")
def override_application(
    application_id: str,
    body: OverrideRequest,
    admin: Admin,
    service: Annotated[AdminService, Depends(get_admin_service)],
) -> OverrideResult:
    return service.override(application_id, body.reason_code, body.comment, admin)


@router.get("/portfolio")
def read_portfolio(
    _admin: Admin, service: Annotated[PortfolioService, Depends(get_portfolio_service)]
) -> PortfolioView:
    return service.portfolio()


@router.get("/audit-log")
def read_audit_log(
    _admin: Admin,
    params: Paging,
    service: Annotated[PortfolioService, Depends(get_portfolio_service)],
    action: AuditAction | None = None,
    entity: str | None = None,
    entity_id: str | None = None,
    actor_id: str | None = None,
    from_date: date | None = None,
    to_date: date | None = None,
) -> Page[AuditEntryView]:
    return service.audit_log(
        entity=entity,
        entity_id=entity_id,
        actor_id=actor_id,
        action=None if action is None else action.value,
        from_date=from_date,
        to_date=to_date,
        limit=params.limit,
        offset=params.offset,
    )
