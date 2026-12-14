"""EP-06: read the business date (any signed-in role, E2-S4); EP-07: advance it (E8-S4 AC3)."""

from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from src.api.dependencies import current_actor, get_clock_service, get_session, require_roles
from src.api.schemas.operations import AdvanceBusinessDateRequest
from src.service.business_date_service import BusinessDateService
from src.service.clock_service import ClockService
from src.types.enums import Role
from src.types.identity import Actor
from src.types.views.clock_views import BusinessDateView

router = APIRouter(prefix="/api/v1", tags=["business-date"])

_ADVANCERS = require_roles(Role.OPERATIONS, Role.ADMIN)
Clock = Annotated[ClockService, Depends(get_clock_service)]


def get_business_date_service(
    session: Annotated[Session, Depends(get_session)],
) -> BusinessDateService:
    return BusinessDateService(session)


@router.get("/business-date")
def read_business_date(
    _actor: Annotated[Actor, Depends(current_actor)], clock: Clock
) -> BusinessDateView:
    return clock.view()


@router.post("/business-date/advance")
def advance_business_date(
    body: AdvanceBusinessDateRequest,
    service: Annotated[BusinessDateService, Depends(get_business_date_service)],
    actor: Annotated[Actor, Depends(_ADVANCERS)],
) -> BusinessDateView:
    """Move the date forward and audit before/after; EOD is not run (buckets wait for it)."""
    return service.advance(body.days, actor)
