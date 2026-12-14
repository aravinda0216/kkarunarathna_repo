"""VULN-004 (learned rule 1): a 422 never echoes a request key that holds PAN/Aadhaar.

Every field path, including an unknown (extra) key, is echoed only in masked form.
"""

from typing import Any

import pytest
from fastapi.testclient import TestClient

from src.api.error_handlers import _field_of
from tests.api.conftest import SignIn
from tests.factories.policy import seed_policy_dict
from tests.factories.underwriting_api import OWNER

GOOD = {
    "product_code": "PERSONAL",
    "amount": "500000.00",
    "tenure_months": 36,
    "declared_monthly_income": "120000.00",
    "date_of_birth": "1990-03-01",
    "pan": "TRLPA0002K",
    "aadhaar": "800000000101",
}


@pytest.mark.parametrize(
    ("key", "masked"),
    [
        ("ABCDE1234F", "XXXXX1234X"),
        ("abcde1234f", "XXXXX1234X"),
        ("123456789012", "XXXX XXXX 9012"),
        ("1234 5678 9012", "XXXX XXXX 9012"),
    ],
)
def test_extra_key_holding_pii_is_masked(
    client: TestClient, sign_in_as: SignIn, key: str, masked: str
) -> None:
    response = client.post(
        "/api/v1/applications", headers=sign_in_as(OWNER), json={**GOOD, key: "x"}
    )
    assert response.status_code == 422
    assert key not in response.text
    assert response.json()["details"]["errors"][0]["field"] == masked


def test_plain_extra_key_is_reported_by_name(client: TestClient, sign_in_as: SignIn) -> None:
    response = client.post(
        "/api/v1/applications", headers=sign_in_as(OWNER), json={**GOOD, "state": "APPROVED"}
    )
    assert response.status_code == 422
    assert [e["field"] for e in response.json()["details"]["errors"]] == ["state"]


def test_publish_rejects_an_extra_key_without_echoing_it(
    client: TestClient, sign_in_as: SignIn
) -> None:
    response = client.post(
        "/api/v1/policies",
        headers=sign_in_as("u-policy-manager"),
        json={"document": seed_policy_dict(), "change_note": "Change", "123456789012": 1},
    )
    assert response.status_code == 422
    assert "123456789012" not in response.text
    assert [e["field"] for e in response.json()["details"]["errors"]] == ["XXXX XXXX 9012"]


@pytest.mark.parametrize(
    ("error", "field"),
    [
        ({"type": "string_type", "loc": ("body", "document", "ABCDE1234F")}, "document.XXXXX1234X"),
        ({"type": "missing", "loc": ("body", "123456789012")}, "XXXX XXXX 9012"),
        ({"type": "missing", "loc": ("body",)}, "body"),
        ({"type": "extra_forbidden", "loc": ("body", "ABCDE1234F")}, "XXXXX1234X"),
    ],
)
def test_field_path_is_redacted(error: dict[str, Any], field: str) -> None:
    assert _field_of(error) == field
