"""E10-S3 AC5 / F210 (Rule 2): every /api/v1/admin operation is ADMIN only.

The operations are enumerated from the application's own route table, so an admin route added
later without the role dependency fails here rather than slipping through.
"""

import re

import pytest
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient

from src.api.app import create_app
from tests.api.conftest import SignIn
from tests.factories.admin_api import (
    ADMIN_ID,
    NON_ADMIN_USERS,
    OVERRIDE_COMMENT,
    OVERRIDE_REASON,
    auto_rejected,
)

PREFIX = "/api/v1/admin"
EXPECTED = {
    ("GET", "/api/v1/admin/applications"),
    ("POST", "/api/v1/admin/applications/{application_id}/override"),
    ("GET", "/api/v1/admin/portfolio"),
    ("GET", "/api/v1/admin/audit-log"),
}
BODY = {"reason_code": OVERRIDE_REASON, "comment": OVERRIDE_COMMENT}


def _admin_operations() -> list[tuple[str, str]]:
    return sorted(
        (method, route.path)
        for route in create_app().routes
        if isinstance(route, APIRoute) and route.path.startswith(PREFIX)
        for method in route.methods or set()
    )


OPERATIONS = _admin_operations()


def _call(client: TestClient, method: str, path: str, headers: dict[str, str]) -> int:
    body = BODY if method != "GET" else None
    return int(client.request(method, path, headers=headers, json=body).status_code)


def test_ac5_route_table_holds_exactly_the_four_admin_operations() -> None:
    assert set(OPERATIONS) == EXPECTED


@pytest.mark.parametrize(("method", "template"), OPERATIONS)
def test_ac5_every_admin_operation_returns_403_for_every_other_role_and_401_anonymous(
    client: TestClient, sign_in_as: SignIn, method: str, template: str
) -> None:
    rejected = auto_rejected()
    path = re.sub(r"\{[^}]+\}", rejected.id, template)

    for role, user_id in NON_ADMIN_USERS.items():
        response = client.request(
            method, path, headers=sign_in_as(user_id), json=BODY if method != "GET" else None
        )
        assert response.status_code == 403, (role, method, template, response.text)
        assert response.json()["code"] == "FORBIDDEN"
        assert response.json()["details"]["required_roles"] == ["ADMIN"]
    assert _call(client, method, path, {}) == 401
    assert _call(client, method, path, {"Authorization": "Bearer not-a-token"}) == 401
    still = client.get(f"{PREFIX}/applications?status=AUTO_REJECTED", headers=sign_in_as(ADMIN_ID))
    assert [item["id"] for item in still.json()["items"]] == [rejected.id]


@pytest.mark.parametrize(("method", "template"), OPERATIONS)
def test_ac5_every_admin_operation_is_allowed_for_admin(
    client: TestClient, sign_in_as: SignIn, method: str, template: str
) -> None:
    path = re.sub(r"\{[^}]+\}", auto_rejected().id, template)

    assert _call(client, method, path, sign_in_as(ADMIN_ID)) == 200
