"""Rule 2 for E6-S2 (F129, F133): every route of the documents and underwriting routers is
guarded: 401 without a token and 403 for every role outside the EP role matrix.

The routes are enumerated from the routers themselves, so a new route without an entry in
ALLOWED fails `test_every_route_has_a_role_rule` instead of slipping through unguarded.
"""

import pytest
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient

from src.api.routers import documents, underwriting
from src.types.enums import Role
from tests.api.conftest import SignIn
from tests.factories.underwriting_api import USER_BY_ROLE, submit, table_counts

_DOC = "/api/v1/applications/{application_id}/documents/{document_id}"
ALLOWED: dict[tuple[str, str], frozenset[Role]] = {
    ("POST", f"{_DOC}/upload"): frozenset({Role.APPLICANT}),
    ("POST", f"{_DOC}/verify"): frozenset({Role.UNDERWRITER}),
    ("POST", f"{_DOC}/reject"): frozenset({Role.UNDERWRITER}),
    ("GET", "/api/v1/underwriting/queue"): frozenset({Role.UNDERWRITER, Role.ADMIN}),
    ("POST", "/api/v1/applications/{application_id}/request-reupload"): frozenset(
        {Role.UNDERWRITER}
    ),
    ("POST", "/api/v1/applications/{application_id}/reject"): frozenset({Role.UNDERWRITER}),
    ("POST", "/api/v1/applications/{application_id}/approve"): frozenset({Role.UNDERWRITER}),
}


def _operations() -> list[tuple[str, str]]:
    return sorted(
        (method, route.path)
        for module in (documents, underwriting)
        for route in module.router.routes
        if isinstance(route, APIRoute)
        for method in route.methods or ()
    )


REFUSALS = [
    (method, path, role)
    for method, path in _operations()
    for role in Role
    if role not in ALLOWED.get((method, path), frozenset())
]


def _concrete(path: str, application_id: str, document_id: str) -> str:
    return path.format(application_id=application_id, document_id=document_id)


def test_every_route_has_a_role_rule() -> None:
    assert _operations() == sorted(ALLOWED)


@pytest.mark.parametrize(("method", "path"), _operations())
def test_every_route_is_401_without_a_token(client: TestClient, method: str, path: str) -> None:
    app = submit()
    before = table_counts()
    response = client.request(method, _concrete(path, app.id, app.documents[0].id))
    assert response.status_code == 401
    assert response.json()["code"] == "UNAUTHENTICATED"
    assert table_counts() == before


@pytest.mark.parametrize(("method", "path", "role"), REFUSALS)
def test_every_route_is_403_for_roles_outside_the_matrix(
    client: TestClient, sign_in_as: SignIn, method: str, path: str, role: Role
) -> None:
    app = submit()
    headers = sign_in_as(USER_BY_ROLE[role])
    before = table_counts()
    response = client.request(method, _concrete(path, app.id, app.documents[0].id), headers=headers)
    assert response.status_code == 403
    assert response.json()["code"] == "FORBIDDEN"
    assert set(response.json()["details"]["required_roles"]) == {
        r.value for r in ALLOWED[(method, path)]
    }
    assert table_counts() == before
