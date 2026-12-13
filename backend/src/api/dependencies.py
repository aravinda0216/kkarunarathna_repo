"""FastAPI dependencies: DB session, pagination, bearer authentication and role checks.

This is the only module that reads the Authorization header. The raw token is handed to
`IdentityService` and never logged or echoed.
"""

from collections.abc import Callable
from typing import Annotated

from fastapi import Depends, Header, Query
from sqlalchemy.orm import Session
from starlette.exceptions import HTTPException

from src.repository.database import get_session
from src.service.clock_service import ClockService
from src.service.identity_service import IdentityService
from src.types.enums import Role
from src.types.errors import ForbiddenError
from src.types.identity import Actor
from src.types.pagination import PageParams

__all__ = [
    "bearer_token",
    "current_actor",
    "get_clock_service",
    "get_identity_service",
    "get_session",
    "page_params",
    "require_roles",
]

_SCHEME = "bearer"
_CHALLENGE = {"WWW-Authenticate": "Bearer"}


def page_params(
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> PageParams:
    """Collection query parameters (api-contracts.md 1.3)."""
    return PageParams(limit=limit, offset=offset)


def _unauthenticated() -> HTTPException:
    return HTTPException(status_code=401, headers=_CHALLENGE)


def bearer_token(authorization: Annotated[str | None, Header()] = None) -> str:
    """The token of an `Authorization: Bearer <token>` header; 401 for anything else."""
    scheme, _, token = (authorization or "").partition(" ")
    token = token.strip()
    if scheme.lower() != _SCHEME or not token or " " in token:
        raise _unauthenticated()
    return token


def get_identity_service(session: Annotated[Session, Depends(get_session)]) -> IdentityService:
    return IdentityService(session)


def get_clock_service(session: Annotated[Session, Depends(get_session)]) -> ClockService:
    return ClockService(session)


def current_actor(
    token: Annotated[str, Depends(bearer_token)],
    service: Annotated[IdentityService, Depends(get_identity_service)],
) -> Actor:
    """The signed-in actor; unknown, revoked or malformed credentials give 401."""
    actor = service.resolve(token)
    if actor is None:
        raise _unauthenticated()
    return actor


def require_roles(*roles: Role) -> Callable[..., Actor]:
    """Dependency factory: authenticate (401), then require one of `roles` (403)."""
    allowed = frozenset(roles)
    required = [role.value for role in roles]

    def dependency(actor: Annotated[Actor, Depends(current_actor)]) -> Actor:
        if actor.role not in allowed:
            raise ForbiddenError(required_roles=required)
        return actor

    return dependency
