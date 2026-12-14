"""EP-13: the 200 body of /policies/validate never echoes a PAN/Aadhaar (learned rule 1)."""

from typing import Any

import pytest
from fastapi.testclient import TestClient

from tests.api.conftest import SignIn
from tests.factories.policy import seed_policy_dict

PAN = "ABCDE1234F"
AADHAAR = "123456789012"


def _validate(client: TestClient, sign_in_as: SignIn, document: dict[str, Any]) -> Any:
    response = client.post(
        "/api/v1/policies/validate",
        headers=sign_in_as("u-policy-manager"),
        json={"document": document},
    )
    assert response.status_code == 200
    assert PAN not in response.text
    assert AADHAAR not in response.text
    return response.json()


@pytest.mark.parametrize("key", [PAN, AADHAAR])
def test_unknown_document_key_is_not_echoed(
    client: TestClient, sign_in_as: SignIn, key: str
) -> None:
    body = _validate(client, sign_in_as, {**seed_policy_dict(), key: 1})
    assert body["valid"] is False
    assert {
        "product_code": None,
        "field": "document",
        "message": "document: Extra inputs are not permitted",
    } in body["errors"]


def test_unknown_product_key_is_reported_on_the_product(
    client: TestClient, sign_in_as: SignIn
) -> None:
    document = seed_policy_dict()
    document["products"][0][PAN] = 1
    body = _validate(client, sign_in_as, document)
    code = document["products"][0]["code"]
    assert {
        "product_code": code,
        "field": "product",
        "message": "Extra inputs are not permitted",
    } in body["errors"]


def test_pii_product_code_is_masked(client: TestClient, sign_in_as: SignIn) -> None:
    document = seed_policy_dict()
    document["products"][0]["code"] = PAN
    document["products"][0]["min_age"] = 99
    body = _validate(client, sign_in_as, document)
    assert {e["product_code"] for e in body["errors"]} == {"XXXXX1234X"}


def test_duplicate_pii_reason_code_is_masked(client: TestClient, sign_in_as: SignIn) -> None:
    document = seed_policy_dict()
    entry = {**document["reason_codes"][0], "code": PAN}
    document["reason_codes"] += [entry, dict(entry)]
    body = _validate(client, sign_in_as, document)
    assert "Code already exists: XXXXX1234X" in {e["message"] for e in body["errors"]}
