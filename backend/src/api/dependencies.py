"""FastAPI dependencies: the request-scoped DB session and pagination parameters."""

from typing import Annotated

from fastapi import Query

from src.repository.database import get_session
from src.types.pagination import PageParams

__all__ = ["get_session", "page_params"]


def page_params(
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> PageParams:
    """Collection query parameters (api-contracts.md 1.3)."""
    return PageParams(limit=limit, offset=offset)
