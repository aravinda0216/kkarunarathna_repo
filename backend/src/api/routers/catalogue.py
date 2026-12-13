"""EP-09: the product catalogue of the ACTIVE policy (E3-S4)."""

from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from src.api.dependencies import current_actor, get_session
from src.service.catalogue_service import CatalogueService, CatalogueView
from src.types.identity import Actor

router = APIRouter(prefix="/api/v1", tags=["catalogue"])


def get_catalogue_service(session: Annotated[Session, Depends(get_session)]) -> CatalogueService:
    return CatalogueService(session)


@router.get("/catalogue")
def get_catalogue(
    _actor: Annotated[Actor, Depends(current_actor)],
    service: Annotated[CatalogueService, Depends(get_catalogue_service)],
) -> CatalogueView:
    return service.get_catalogue()
