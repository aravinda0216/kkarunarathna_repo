"""EP-14: publishing policies (E4-S1 AC3)."""

import pytest
from fastapi.testclient import TestClient

from tests.api.conftest import SignIn
from tests.api.test_policies_write import _body, _counts
from tests.factories.policy import edited_policy, seed_policy_dict


def test_publish_creates_the_next_version(client: TestClient, sign_in_as: SignIn) -> None:
    manager = sign_in_as("u-policy-manager")
    response = client.post(
        "/api/v1/policies", headers=manager, json=_body(edited_policy(annual_rate="14.00"), "Rate")
    )
    assert response.status_code == 201
    assert response.headers["Location"] == "/api/v1/policies/2"
    body = response.json()
    assert (body["version"], body["status"], body["source"]) == (2, "ACTIVE", "EDITOR")
    assert body["change_note"] == "Rate"
    assert body["published_by"] == "u-policy-manager"
    assert "document" not in body
    active = client.get("/api/v1/policies/active", headers=manager).json()
    assert active["version"] == 2


def test_publish_audits_the_change(client: TestClient, sign_in_as: SignIn) -> None:
    headers = sign_in_as("u-policy-manager")
    before = _counts()
    client.post(
        "/api/v1/policies",
        headers=headers,
        json=_body(edited_policy(annual_rate="14.00")),
    )
    assert _counts() == (before[0] + 1, before[1] + 1)


def test_invalid_document_is_422_with_errors_and_writes_nothing(
    client: TestClient, sign_in_as: SignIn
) -> None:
    headers = sign_in_as("u-policy-manager")
    before = _counts()
    response = client.post(
        "/api/v1/policies",
        headers=headers,
        json=_body(edited_policy(min_age=60, max_age=30)),
    )
    assert response.status_code == 422
    body = response.json()
    assert body["code"] == "VALIDATION_ERROR"
    assert any(e["field"] == "min_age" for e in body["details"]["errors"])
    assert _counts() == before


@pytest.mark.parametrize("note", ["", "   ", "x" * 501])
def test_bad_change_note_is_422(client: TestClient, sign_in_as: SignIn, note: str) -> None:
    headers = sign_in_as("u-policy-manager")
    before = _counts()
    response = client.post(
        "/api/v1/policies",
        headers=headers,
        json=_body(seed_policy_dict(), note),
    )
    assert response.status_code == 422
    assert any(e["field"] == "change_note" for e in response.json()["details"]["errors"])
    assert _counts() == before


def test_missing_change_note_is_422(client: TestClient, sign_in_as: SignIn) -> None:
    response = client.post(
        "/api/v1/policies",
        headers=sign_in_as("u-policy-manager"),
        json={"document": seed_policy_dict()},
    )
    assert response.status_code == 422


def test_json_number_money_is_422_and_writes_nothing(
    client: TestClient, sign_in_as: SignIn
) -> None:
    """api-contracts 1.2: a JSON number for a money field -> 422 VALIDATION_ERROR."""
    document = seed_policy_dict()
    document["products"][0]["min_monthly_income"] = 30000
    headers = sign_in_as("u-policy-manager")
    before = _counts()
    response = client.post(
        "/api/v1/policies",
        headers=headers,
        json={"document": document, "change_note": "Raise PERSONAL minimum income"},
    )
    assert response.status_code == 422
    body = response.json()
    assert body["code"] == "VALIDATION_ERROR"
    assert any(e["field"] == "min_monthly_income" for e in body["details"]["errors"])
    assert _counts() == before
