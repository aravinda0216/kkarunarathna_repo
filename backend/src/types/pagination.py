"""Pagination envelope and query parameters (api-contracts.md section 1.5)."""

from pydantic import BaseModel, ConfigDict, Field


class PageParams(BaseModel):
    """Query parameters for collection endpoints."""

    model_config = ConfigDict(frozen=True)

    limit: int = Field(default=50, ge=1, le=200)
    offset: int = Field(default=0, ge=0)


class Page[T](BaseModel):
    """One page of a collection."""

    items: list[T]
    total: int = Field(ge=0)
    limit: int = Field(ge=1)
    offset: int = Field(ge=0)
