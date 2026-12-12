"""EP-01 GET /health (E1-S4 AC1)."""

from fastapi import APIRouter

from src.api.schemas.common import HealthResponse

router = APIRouter()


@router.get("/health")
def health() -> HealthResponse:
    return HealthResponse(status="ok")
