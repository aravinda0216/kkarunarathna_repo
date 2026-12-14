"""E3-S4 / F069-F073: GET /api/v1/catalogue built from the ACTIVE policy."""

import re
from typing import Any

import pytest
from fastapi.testclient import TestClient

from src.api.dependencies import current_actor
from src.repository import database
from src.service.policy_service import PolicyService
from src.types.enums import Role
from src.types.identity import Actor
from tests.api.conftest import SignIn
from tests.factories.policy import edited_policy

URL = "/api/v1/catalogue"
TWO_DECIMALS = re.compile(r"^\d+\.\d{2}$")
DECIMAL_KEYS = {"min_monthly_income", "min_amount", "max_amount", "annual_rate"}
CUT_OFFS = {"auto_approve_score", "auto_reject_score"}


def _seeded_user_ids(client: TestClient) -> list[str]:
    response = client.get("/api/v1/auth/users", params={"limit": 200})
    assert response.status_code == 200, response.text
    return [user["id"] for user in response.json()["items"]]


def _walk(node: Any) -> list[tuple[str, Any]]:
    """Every (key, value) pair in a JSON document, depth first."""
    pairs: list[tuple[str, Any]] = []
    if isinstance(node, dict):
        for key, value in node.items():
            pairs.append((key, value))
            pairs.extend(_walk(value))
    elif isinstance(node, list):
        for item in node:
            pairs.extend(_walk(item))
    return pairs


def test_every_seeded_role_gets_the_three_seed_products(
    client: TestClient, sign_in_as: SignIn
) -> None:
    user_ids = _seeded_user_ids(client)
    assert {"u-applicant-1", "u-admin"} <= set(user_ids)
    for user_id in user_ids:
        response = client.get(URL, headers=sign_in_as(user_id))
        assert response.status_code == 200, (user_id, response.text)
        body = response.json()
        assert body["policy_version"] == 1
        assert [p["product_code"] for p in body["products"]] == ["PERSONAL", "VEHICLE", "EDUCATION"]


def test_every_role_is_represented_among_the_seeded_users(client: TestClient) -> None:
    roles = {user["role"] for user in client.get("/api/v1/auth/users").json()["items"]}
    assert roles == {role.value for role in Role}


def test_missing_token_is_unauthenticated(client: TestClient) -> None:
    response = client.get(URL)

    assert response.status_code == 401
    assert response.json()["code"] == "UNAUTHENTICATED"


def test_garbage_token_is_unauthenticated(client: TestClient) -> None:
    assert client.get(URL, headers={"Authorization": "Bearer nope"}).status_code == 401


def test_money_and_rate_are_two_decimal_strings_and_cut_offs_are_absent(
    client: TestClient, sign_in_as: SignIn
) -> None:
    body = client.get(URL, headers=sign_in_as("u-applicant-1")).json()

    pairs = _walk(body)
    decimal_pairs = [(key, value) for key, value in pairs if key in DECIMAL_KEYS]
    assert len(decimal_pairs) == len(body["products"]) * len(DECIMAL_KEYS)
    for key, value in decimal_pairs:
        assert isinstance(value, str), (key, value)
        assert TWO_DECIMALS.match(value), (key, value)
    assert CUT_OFFS.isdisjoint(key for key, _ in pairs)


def test_publishing_a_new_version_is_visible_on_the_next_request(
    client: TestClient, sign_in_as: SignIn
) -> None:
    headers = sign_in_as("u-applicant-1")
    assert client.get(URL, headers=headers).json()["policy_version"] == 1

    with database.SessionLocal() as session:
        actor = Actor(user_id="u-policy-manager", role=Role.POLICY_MANAGER, display_name="Priya")
        PolicyService(session).publish(
            edited_policy(annual_rate="14.25", max_amount="1800000"), "Raise rate", actor
        )
        session.commit()

    body = client.get(URL, headers=headers).json()
    assert body["policy_version"] == 2
    assert body["products"][0]["annual_rate"] == "14.25"
    assert body["products"][0]["max_amount"] == "1800000.00"


def test_dependency_override_replaces_the_actor_check(app: Any, client: TestClient) -> None:
    app.dependency_overrides[current_actor] = lambda: Actor(
        user_id="u-admin", role=Role.ADMIN, display_name="Arjun"
    )

    assert client.get(URL).status_code == 200


@pytest.mark.parametrize("method", ["post", "put", "delete"])
def test_catalogue_is_read_only(client: TestClient, sign_in_as: SignIn, method: str) -> None:
    response = client.request(method, URL, headers=sign_in_as("u-admin"))

    assert response.status_code == 405
