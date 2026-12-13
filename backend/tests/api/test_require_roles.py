"""E2-S4 AC4 / F048: current_actor and require_roles on probe routes (401 > 403 > 422)."""

from typing import Annotated, Any

import pytest
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient
from pydantic import BaseModel

from src.api.dependencies import current_actor, require_roles
from src.types.enums import Role
from src.types.errors import ForbiddenError
from src.types.identity import Actor
from tests.api.conftest import SignIn

USERS = {
    "u-applicant-1": "APPLICANT",
    "u-applicant-2": "APPLICANT",
    "u-policy-manager": "POLICY_MANAGER",
    "u-underwriter": "UNDERWRITER",
    "u-operations": "OPERATIONS",
    "u-admin": "ADMIN",
}
# route -> roles reported in 403 details (None: any signed-in role)
ROUTES: dict[str, list[str] | None] = {
    "/__probe/any": None,
    "/__probe/admin": ["ADMIN"],
    "/__probe/ops-admin": ["OPERATIONS", "ADMIN"],
    "/__probe/underwriter": ["UNDERWRITER"],
    "/__probe/policy-manager": ["POLICY_MANAGER"],
    "/__probe/applicant": ["APPLICANT"],
}


class Body(BaseModel):
    amount: int


def _who(actor: Actor) -> dict[str, str]:
    return {"user_id": actor.user_id, "role": actor.role.value}


@pytest.fixture
def probes(app: FastAPI) -> FastAPI:
    @app.get("/__probe/any")
    def any_role(actor: Annotated[Actor, Depends(current_actor)]) -> dict[str, str]:
        return _who(actor)

    @app.get("/__probe/admin")
    def admin_only(actor: Annotated[Actor, Depends(require_roles(Role.ADMIN))]) -> dict[str, str]:
        return _who(actor)

    @app.get("/__probe/ops-admin")
    def ops_admin(
        actor: Annotated[Actor, Depends(require_roles(Role.OPERATIONS, Role.ADMIN))],
    ) -> dict[str, str]:
        return _who(actor)

    @app.get("/__probe/underwriter")
    def underwriter(
        actor: Annotated[Actor, Depends(require_roles(Role.UNDERWRITER))],
    ) -> dict[str, str]:
        return _who(actor)

    @app.get("/__probe/policy-manager")
    def policy_manager(
        actor: Annotated[Actor, Depends(require_roles(Role.POLICY_MANAGER))],
    ) -> dict[str, str]:
        return _who(actor)

    @app.get("/__probe/applicant")
    def applicant(
        actor: Annotated[Actor, Depends(require_roles(Role.APPLICANT))],
    ) -> dict[str, str]:
        return _who(actor)

    @app.post("/__probe/admin-body")
    def admin_body(
        body: Body, actor: Annotated[Actor, Depends(require_roles(Role.ADMIN))]
    ) -> dict[str, str]:
        return _who(actor)

    return app


def _assert_envelope(
    response: Any, status: int, code: str, details: dict[str, Any] | None = None
) -> None:
    assert response.status_code == status, response.text
    body = response.json()
    assert set(body) == {"code", "message", "details"}
    assert body["code"] == code
    assert body["message"]
    if details is not None:
        assert body["details"] == details


def test_every_role_against_every_probe_route(
    probes: FastAPI, client: TestClient, sign_in_as: SignIn
) -> None:
    counts = {"ok": 0, "forbidden": 0, "unauthenticated": 0}
    headers = {user_id: sign_in_as(user_id) for user_id in USERS}
    for path, allowed in ROUTES.items():
        for user_id, role in USERS.items():
            response = client.get(path, headers=headers[user_id])
            if allowed is None or role in allowed:
                assert response.status_code == 200
                assert response.json() == {"user_id": user_id, "role": role}
                counts["ok"] += 1
            else:
                _assert_envelope(response, 403, "FORBIDDEN", {"required_roles": allowed})
                counts["forbidden"] += 1
        tampered = headers["u-admin"]["Authorization"][:-1] + "x"
        for bad in ({}, {"Authorization": "Bearer bogus"}, {"Authorization": tampered}):
            _assert_envelope(client.get(path, headers=bad), 401, "UNAUTHENTICATED", {})
            counts["unauthenticated"] += 1
    assert counts == {"ok": 13, "forbidden": 23, "unauthenticated": 18}


def test_admin_route_is_403_for_an_applicant_and_200_for_the_admin(
    probes: FastAPI, client: TestClient, sign_in_as: SignIn
) -> None:
    assert client.get("/__probe/admin", headers=sign_in_as("u-applicant-1")).status_code == 403
    assert client.get("/__probe/admin", headers=sign_in_as("u-admin")).status_code == 200


def test_authentication_precedes_authorisation_precedes_validation(
    probes: FastAPI, client: TestClient, sign_in_as: SignIn
) -> None:
    invalid = {"amount": "not-a-number"}
    _assert_envelope(client.post("/__probe/admin-body", json=invalid), 401, "UNAUTHENTICATED", {})
    _assert_envelope(
        client.post("/__probe/admin-body", json=invalid, headers=sign_in_as("u-applicant-1")),
        403,
        "FORBIDDEN",
        {"required_roles": ["ADMIN"]},
    )
    response = client.post("/__probe/admin-body", json=invalid, headers=sign_in_as("u-admin"))
    _assert_envelope(response, 422, "VALIDATION_ERROR")
    assert response.json()["details"]["errors"]
    ok = client.post("/__probe/admin-body", json={"amount": 1}, headers=sign_in_as("u-admin"))
    assert ok.status_code == 200


def test_correlation_id_is_echoed_on_401_and_403(
    probes: FastAPI, client: TestClient, sign_in_as: SignIn
) -> None:
    forbidden = client.get(
        "/__probe/admin", headers={**sign_in_as("u-applicant-1"), "X-Correlation-ID": "probe-403-1"}
    )
    assert forbidden.headers["x-correlation-id"] == "probe-403-1"
    unauthenticated = client.get("/__probe/admin", headers={"X-Correlation-ID": "probe-401-1"})
    assert unauthenticated.headers["x-correlation-id"] == "probe-401-1"


def test_forbidden_never_echoes_the_token(
    probes: FastAPI, client: TestClient, sign_in_as: SignIn
) -> None:
    headers = sign_in_as("u-applicant-1")
    token = headers["Authorization"].removeprefix("Bearer ")
    assert token not in client.get("/__probe/admin", headers=headers).text


def test_a_signed_out_token_is_refused_by_a_guarded_route(
    probes: FastAPI, client: TestClient, sign_in_as: SignIn
) -> None:
    headers = sign_in_as("u-admin")
    assert client.get("/__probe/admin", headers=headers).status_code == 200
    client.post("/api/v1/auth/sign-out", headers=headers)
    _assert_envelope(client.get("/__probe/admin", headers=headers), 401, "UNAUTHENTICATED", {})


def test_required_roles_follow_the_declaration_order() -> None:
    dependency = require_roles(Role.OPERATIONS, Role.ADMIN)
    actor = Actor(user_id="u-applicant-1", role=Role.APPLICANT, display_name="Asha Verma")
    with pytest.raises(ForbiddenError) as caught:
        dependency(actor)
    assert caught.value.required_roles == ["OPERATIONS", "ADMIN"]
    admin = Actor(user_id="u-admin", role=Role.ADMIN, display_name="Arjun Kapoor")
    assert dependency(admin) is admin
