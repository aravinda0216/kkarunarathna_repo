"""VULN-004/VULN-008 (learned rule 1): a 422 never echoes a request key that may hold PAN/Aadhaar.

An unknown (extra) key is echoed only when it is letters/underscores alone; otherwise it is
reported at its parent. Every echoed field path is also redacted.
"""

from typing import Any

import pytest
from fastapi.testclient import TestClient

from src.api.error_handlers import _field_of
from tests.api.conftest import SignIn
from tests.factories.applications_api import (
    APPLICATIONS,
    RAW_AADHAAR,
    RAW_AADHAAR_SPACED,
    RAW_PAN,
    submit_body,
)
from tests.factories.policy import seed_policy_dict
from tests.factories.underwriting_api import OWNER

PII_KEYS = [
    RAW_PAN,
    RAW_PAN.lower(),
    RAW_AADHAAR,
    RAW_AADHAAR_SPACED,
    "1234.5678.9012",
    "1234_5678_9012",
]


@pytest.mark.parametrize("key", PII_KEYS)
def test_extra_key_with_digits_is_reported_at_its_parent(
    client: TestClient, sign_in_as: SignIn, key: str
) -> None:
    response = client.post(APPLICATIONS, headers=sign_in_as(OWNER), json=submit_body(**{key: "x"}))
    assert response.status_code == 422
    assert key not in response.text
    assert [e["field"] for e in response.json()["details"]["errors"]] == ["body"]


def test_plain_extra_key_is_reported_by_name(client: TestClient, sign_in_as: SignIn) -> None:
    response = client.post(
        APPLICATIONS, headers=sign_in_as(OWNER), json=submit_body(state="APPROVED")
    )
    assert response.status_code == 422
    assert [e["field"] for e in response.json()["details"]["errors"]] == ["state"]


def test_publish_rejects_an_extra_key_without_echoing_it(
    client: TestClient, sign_in_as: SignIn
) -> None:
    response = client.post(
        "/api/v1/policies",
        headers=sign_in_as("u-policy-manager"),
        json={"document": seed_policy_dict(), "change_note": "Change", RAW_AADHAAR: 1},
    )
    assert response.status_code == 422
    assert RAW_AADHAAR not in response.text
    assert [e["field"] for e in response.json()["details"]["errors"]] == ["body"]


# Synthetic FastAPI error entries: they pin the masking rule independently of any one schema.
@pytest.mark.parametrize(
    ("error", "field"),
    [
        ({"type": "string_type", "loc": ("body", "document", RAW_PAN)}, "document.XXXXX1234X"),
        ({"type": "missing", "loc": ("body", RAW_AADHAAR)}, "XXXX XXXX 9012"),
        ({"type": "missing", "loc": ("body",)}, "body"),
        ({"type": "extra_forbidden", "loc": ("body", RAW_PAN)}, "body"),
        ({"type": "extra_forbidden", "loc": ("body", "meta", "1234.5678.9012")}, "meta"),
        ({"type": "extra_forbidden", "loc": ("body", "meta", "role")}, "meta.role"),
    ],
)
def test_field_path_is_masked(error: dict[str, Any], field: str) -> None:
    assert _field_of(error) == field
