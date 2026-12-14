"""EP-06: read the business date (any signed-in role, E2-S4); EP-07: advance it (E8-S4 AC3)."""

from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from src.api.dependencies import current_actor, get_clock_service, get_session, require_roles
from src.api.schemas.operations import AdvanceBusinessDateRequest
from src.service.audit_service import AuditService
from src.service.clock_service import ClockService
from src.types.enums import AuditAction, Role
from src.types.identity import Actor
from src.types.views.clock_views import BusinessDateView

router = APIRouter(prefix="/api/v1", tags=["business-date"])

_ADVANCERS = require_roles(Role.OPERATIONS, Role.ADMIN)
_ENTITY = "business_date"
Clock = Annotated[ClockService, Depends(get_clock_service)]


def get_audit_service(session: Annotated[Session, Depends(get_session)]) -> AuditService:
    return AuditService(session)


@router.get("/business-date")
def read_business_date(
    _actor: Annotated[Actor, Depends(current_actor)], clock: Clock
) -> BusinessDateView:
    return clock.view()


@router.post("/business-date/advance")
def advance_business_date(
    body: AdvanceBusinessDateRequest,
    clock: Clock,
    audit: Annotated[AuditService, Depends(get_audit_service)],
    actor: Annotated[Actor, Depends(_ADVANCERS)],
) -> BusinessDateView:
    """Move the date forward and audit before/after; EOD is not run (buckets wait for it)."""
    before = clock.today()
    after = clock.advance(body.days)
    audit.record(
        actor.user_id,
        actor.role,
        AuditAction.BUSINESS_DATE_ADVANCED,
        _ENTITY,
        after.isoformat(),
        f"Business date advanced by {body.days} days from {before} to {after}",
        None,
        changes={
            "before": {"business_date": before.isoformat()},
            "after": {"business_date": after.isoformat()},
        },
    )
    return clock.view()
