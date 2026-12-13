"""EP-36: editor metadata (E4-S1 AC5, AMD-001)."""

import pytest
from fastapi.testclient import TestClient

from src.types.enums import Role
from src.types.policy_validation import KNOWN_DOCUMENT_TYPES, REQUIRED_REASON_CODES
from tests.api.conftest import SignIn
from tests.api.test_policies_read import USER_BY_ROLE
from tests.factories.policy import seed_policy_dict

URL = "/api/v1/policies/editor-metadata"


@pytest.mark.parametrize("role", list(Role))
def test_role_matrix(client: TestClient, sign_in_as: SignIn, role: Role) -> None:
    response = client.get(URL, headers=sign_in_as(USER_BY_ROLE[role]))
    assert response.status_code == (200 if role in {Role.POLICY_MANAGER, Role.ADMIN} else 403)


def test_requires_a_token(client: TestClient) -> None:
    assert client.get(URL).status_code == 401


def test_returns_constants_sorted(client: TestClient, sign_in_as: SignIn) -> None:
    body = client.get(URL, headers=sign_in_as("u-admin")).json()
    assert body["required_reason_codes"] == list(REQUIRED_REASON_CODES)
    expected = [{"document_type": c, "label": label} for c, label in sorted(KNOWN_DOCUMENT_TYPES)]
    assert body["document_types"] == expected


def test_merges_types_from_published_versions(client: TestClient, sign_in_as: SignIn) -> None:
    manager = sign_in_as("u-policy-manager")
    document = seed_policy_dict()
    document["products"][0]["required_documents"].append(
        {"document_type": "AAA_CUSTOM", "label": "Custom"}
    )
    assert (
        client.post(
            "/api/v1/policies", headers=manager, json={"document": document, "change_note": "doc"}
        ).status_code
        == 201
    )
    types = client.get(URL, headers=manager).json()["document_types"]
    codes = [t["document_type"] for t in types]
    assert codes == sorted(codes)
    assert types[0] == {"document_type": "AAA_CUSTOM", "label": "Custom"}
    assert {c for c, _ in KNOWN_DOCUMENT_TYPES} <= set(codes)


def test_is_not_swallowed_by_the_version_route(client: TestClient, sign_in_as: SignIn) -> None:
    assert client.get(URL, headers=sign_in_as("u-admin")).status_code != 422
