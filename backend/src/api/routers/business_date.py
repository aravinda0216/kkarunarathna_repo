"""EP-06: the business date, readable by any signed-in role (E2-S4)."""

from typing import Annotated

from fastapi import APIRouter, Depends

from src.api.dependencies import current_actor, get_clock_service
from src.service.clock_service import ClockService
from src.types.identity import Actor
from src.types.views.clock_views import BusinessDateView

router = APIRouter(prefix="/api/v1", tags=["business-date"])


@router.get("/business-date")
def read_business_date(
    _actor: Annotated[Actor, Depends(current_actor)],
    clock: Annotated[ClockService, Depends(get_clock_service)],
) -> BusinessDateView:
    return clock.view()
