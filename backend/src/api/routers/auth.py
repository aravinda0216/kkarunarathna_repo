"""EP-02..EP-05: user list, stub sign-in, sign-out and the current user (E2-S4)."""

from typing import Annotated

from fastapi import APIRouter, Depends, Response

from src.api.dependencies import (
    bearer_token,
    current_actor,
    get_identity_service,
    page_params,
    require_demo_auth,
)
from src.api.schemas.auth import SignInRequest
from src.service.identity_service import IdentityService
from src.types.identity import Actor
from src.types.pagination import Page, PageParams
from src.types.views.identity_views import MeView, SignInResponse, UserView

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])

Service = Annotated[IdentityService, Depends(get_identity_service)]


@router.get("/users", dependencies=[Depends(require_demo_auth)])
def list_users(
    params: Annotated[PageParams, Depends(page_params)], service: Service
) -> Page[UserView]:
    return service.list_users(params.limit, params.offset)


@router.post("/sign-in", dependencies=[Depends(require_demo_auth)])
def sign_in(body: SignInRequest, service: Service) -> SignInResponse:
    return service.sign_in(body.user_id)


@router.post("/sign-out", status_code=204, response_class=Response)
def sign_out(
    _actor: Annotated[Actor, Depends(current_actor)],
    token: Annotated[str, Depends(bearer_token)],
    service: Service,
) -> Response:
    service.sign_out(token)
    return Response(status_code=204)


@router.get("/me")
def me(actor: Annotated[Actor, Depends(current_actor)], service: Service) -> MeView:
    return service.me(actor)
