"""EP-08: run the end-of-day bucket job synchronously (E8-S4 AC4, AC5)."""

from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from src.api.dependencies import get_session, require_roles
from src.service.delinquency_service import DelinquencyService
from src.types.enums import Role
from src.types.identity import Actor
from src.types.views.operations_views import EodResult

router = APIRouter(prefix="/api/v1/operations", tags=["operations"])

_OPERATIONS = require_roles(Role.OPERATIONS)


def get_delinquency_service(
    session: Annotated[Session, Depends(get_session)],
) -> DelinquencyService:
    return DelinquencyService(session)


@router.post("/eod")
def run_end_of_day(
    service: Annotated[DelinquencyService, Depends(get_delinquency_service)],
    actor: Annotated[Actor, Depends(_OPERATIONS)],
) -> EodResult:
    return service.run_eod(actor)
