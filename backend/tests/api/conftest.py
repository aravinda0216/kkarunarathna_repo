"""API test helpers: signing in as a seeded user through the real endpoint."""

from collections.abc import Callable

import pytest
from fastapi.testclient import TestClient

SignIn = Callable[[str], dict[str, str]]


@pytest.fixture
def sign_in_as(client: TestClient) -> SignIn:
    """`sign_in_as("u-admin")` returns the Authorization headers of a fresh session."""

    def sign_in(user_id: str) -> dict[str, str]:
        response = client.post("/api/v1/auth/sign-in", json={"user_id": user_id})
        assert response.status_code == 200, response.text
        return {"Authorization": f"Bearer {response.json()['token']}"}

    return sign_in
