"""EP-13/EP-14: policy responses never echo a PAN/Aadhaar (learned rule 1, VULN-007)."""

from typing import Any

import pytest
from fastapi.testclient import TestClient

from tests.api.conftest import SignIn
from tests.factories.applications_api import RAW_AADHAAR, RAW_PAN
from tests.factories.policy import seed_policy_dict

MANAGER = "u-policy-manager"


def _validate_without_pii_echo(
    client: TestClient, sign_in_as: SignIn, document: dict[str, Any]
) -> Any:
    response = client.post(
        "/api/v1/policies/validate", headers=sign_in_as(MANAGER), json={"document": document}
    )
    assert response.status_code == 200
    assert RAW_PAN not in response.text
    assert RAW_AADHAAR not in response.text
    return response.json()


@pytest.mark.parametrize("key", [RAW_PAN, RAW_AADHAAR])
def test_unknown_document_key_is_not_echoed(
    client: TestClient, sign_in_as: SignIn, key: str
) -> None:
    body = _validate_without_pii_echo(client, sign_in_as, {**seed_policy_dict(), key: 1})
    assert body["valid"] is False
    expected = {
        "product_code": None,
        "field": "document",
        "message": "document: Extra inputs are not permitted",
    }
    assert expected in body["errors"]


def test_unknown_product_key_is_reported_on_the_product(
    client: TestClient, sign_in_as: SignIn
) -> None:
    document = seed_policy_dict()
    document["products"][0][RAW_PAN] = 1
    body = _validate_without_pii_echo(client, sign_in_as, document)
    expected = {
        "product_code": document["products"][0]["code"],
        "field": "product",
        "message": "Extra inputs are not permitted",
    }
    assert expected in body["errors"]


def test_pii_product_code_is_masked(client: TestClient, sign_in_as: SignIn) -> None:
    document = seed_policy_dict()
    document["products"][0]["code"] = RAW_PAN
    document["products"][0]["min_age"] = 99  # min_age >= max_age forces an error on this product
    body = _validate_without_pii_echo(client, sign_in_as, document)
    assert {e["product_code"] for e in body["errors"]} == {"XXXXX1234X"}


def test_duplicate_pii_reason_code_is_masked(client: TestClient, sign_in_as: SignIn) -> None:
    document = seed_policy_dict()
    entry = {**document["reason_codes"][0], "code": RAW_PAN}
    document["reason_codes"] += [entry, dict(entry)]
    body = _validate_without_pii_echo(client, sign_in_as, document)
    assert "Code already exists: XXXXX1234X" in {e["message"] for e in body["errors"]}


def test_change_note_is_stored_masked(client: TestClient, sign_in_as: SignIn) -> None:
    headers = sign_in_as(MANAGER)
    note = f"Tidy-up after ticket {RAW_PAN} / {RAW_AADHAAR}"
    published = client.post(
        "/api/v1/policies",
        headers=headers,
        json={"document": seed_policy_dict(), "change_note": note},
    )
    assert published.status_code == 201
    listed = client.get("/api/v1/policies", headers=headers)
    version = client.get(published.headers["Location"], headers=headers)
    for response in (published, listed, version):
        assert RAW_PAN not in response.text
        assert RAW_AADHAAR not in response.text
    assert published.json()["change_note"] == "Tidy-up after ticket XXXXX1234X / XXXX XXXX 9012"
