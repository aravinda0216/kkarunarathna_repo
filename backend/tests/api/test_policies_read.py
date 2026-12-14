"""EP-10, EP-11, EP-12: browsing policy versions (E4-S1 AC1)."""

import pytest
from fastapi.testclient import TestClient

from src.types.enums import Role
from tests.api.conftest import SignIn
from tests.factories.policy import edited_policy

READ_ROLES = {Role.POLICY_MANAGER, Role.ADMIN, Role.UNDERWRITER}
USER_BY_ROLE = {
    Role.APPLICANT: "u-applicant-1",
    Role.POLICY_MANAGER: "u-policy-manager",
    Role.UNDERWRITER: "u-underwriter",
    Role.OPERATIONS: "u-operations",
    Role.ADMIN: "u-admin",
}
READ_PATHS = ["/api/v1/policies", "/api/v1/policies/active", "/api/v1/policies/1"]


def test_every_role_is_covered_by_the_matrix() -> None:
    assert set(USER_BY_ROLE) == set(Role)


@pytest.mark.parametrize("path", READ_PATHS)
@pytest.mark.parametrize("role", list(Role))
def test_read_role_matrix(client: TestClient, sign_in_as: SignIn, role: Role, path: str) -> None:
    response = client.get(path, headers=sign_in_as(USER_BY_ROLE[role]))
    assert response.status_code == (200 if role in READ_ROLES else 403)


@pytest.mark.parametrize("path", READ_PATHS)
def test_read_requires_a_token(client: TestClient, path: str) -> None:
    assert client.get(path).status_code == 401


def test_active_returns_full_document_with_version(client: TestClient, sign_in_as: SignIn) -> None:
    body = client.get("/api/v1/policies/active", headers=sign_in_as("u-underwriter")).json()
    assert body["version"] == 1
    assert body["status"] == "ACTIVE"
    assert body["document"]["products"]
    assert body["document"]["reason_codes"]


def test_history_is_a_page_newest_first(client: TestClient, sign_in_as: SignIn) -> None:
    manager = sign_in_as("u-policy-manager")
    client.post(
        "/api/v1/policies",
        headers=manager,
        json={"document": edited_policy(annual_rate="14.00"), "change_note": "rate"},
    )
    page = client.get("/api/v1/policies", headers=manager).json()
    assert [item["version"] for item in page["items"]] == [2, 1]
    assert [item["status"] for item in page["items"]] == ["ACTIVE", "SUPERSEDED"]
    assert (page["total"], page["limit"], page["offset"]) == (2, 50, 0)
    assert all("document" not in item for item in page["items"])
    assert page["items"][0]["published_by_name"] == "Priya Nair"


def test_history_honours_limit_and_offset(client: TestClient, sign_in_as: SignIn) -> None:
    manager = sign_in_as("u-policy-manager")
    client.post(
        "/api/v1/policies",
        headers=manager,
        json={"document": edited_policy(annual_rate="14.00"), "change_note": "rate"},
    )
    page = client.get("/api/v1/policies?limit=1&offset=1", headers=manager).json()
    assert [item["version"] for item in page["items"]] == [1]
    assert page["total"] == 2


def test_specific_version_returns_that_snapshot(client: TestClient, sign_in_as: SignIn) -> None:
    manager = sign_in_as("u-policy-manager")
    edited = edited_policy(annual_rate="14.00")
    client.post(
        "/api/v1/policies", headers=manager, json={"document": edited, "change_note": "rate"}
    )
    first = client.get("/api/v1/policies/1", headers=manager).json()
    second = client.get("/api/v1/policies/2", headers=manager).json()
    assert first["status"] == "SUPERSEDED"
    assert first["document"]["products"][0]["annual_rate"] != "14.00"
    assert second["document"]["products"][0]["annual_rate"] == "14.00"


def test_unknown_version_is_404(client: TestClient, sign_in_as: SignIn) -> None:
    response = client.get("/api/v1/policies/99", headers=sign_in_as("u-admin"))
    assert response.status_code == 404
    assert response.json()["code"] == "NOT_FOUND"


@pytest.mark.parametrize("bad", ["abc", "0", "-1"])
def test_invalid_version_is_422(client: TestClient, sign_in_as: SignIn, bad: str) -> None:
    response = client.get(f"/api/v1/policies/{bad}", headers=sign_in_as("u-admin"))
    assert response.status_code == 422
