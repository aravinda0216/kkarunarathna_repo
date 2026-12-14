"""EP-13, EP-14: authorisation and validation (E4-S1 AC2, AC4)."""

from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from src.repository import database
from src.types.enums import Role
from tests.api.conftest import SignIn
from tests.api.test_policies_read import USER_BY_ROLE
from tests.factories.policy import edited_policy, seed_policy_dict

WRITE_PATHS = ["/api/v1/policies", "/api/v1/policies/validate"]


def _counts() -> tuple[int, int]:
    with database.SessionLocal() as session:
        versions = session.execute(text("SELECT COUNT(*) FROM policy_versions")).scalar_one()
        audits = session.execute(text("SELECT COUNT(*) FROM audit_log")).scalar_one()
    return versions, audits


def _body(document: dict[str, Any], note: str = "Change") -> dict[str, Any]:
    return {"document": document, "change_note": note}


@pytest.mark.parametrize("path", WRITE_PATHS)
@pytest.mark.parametrize("role", list(Role))
def test_write_role_matrix(client: TestClient, sign_in_as: SignIn, role: Role, path: str) -> None:
    headers = sign_in_as(USER_BY_ROLE[role])
    before = _counts()
    response = client.post(path, headers=headers, json=_body(seed_policy_dict()))
    if role is Role.POLICY_MANAGER:
        assert response.status_code == (201 if path == "/api/v1/policies" else 200)
    else:
        assert response.status_code == 403
        assert response.json()["details"]["required_roles"] == ["POLICY_MANAGER"]
        assert _counts()[0] == before[0]


@pytest.mark.parametrize("path", WRITE_PATHS)
def test_write_requires_a_token(client: TestClient, path: str) -> None:
    assert client.post(path, json=_body(seed_policy_dict())).status_code == 401


def test_validate_accepts_a_valid_document(client: TestClient, sign_in_as: SignIn) -> None:
    response = client.post(
        "/api/v1/policies/validate",
        headers=sign_in_as("u-policy-manager"),
        json={"document": seed_policy_dict()},
    )
    assert response.status_code == 200
    assert response.json() == {"valid": True, "errors": []}


def test_validate_reports_errors_and_writes_nothing(client: TestClient, sign_in_as: SignIn) -> None:
    headers = sign_in_as("u-policy-manager")
    before = _counts()
    response = client.post(
        "/api/v1/policies/validate",
        headers=headers,
        json={"document": edited_policy(min_age=60, max_age=30)},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["valid"] is False
    assert {
        "product_code": "PERSONAL",
        "field": "min_age",
        "message": "Minimum age must be less than maximum age",
    } in body["errors"]
    assert _counts() == before


def test_validate_valid_document_writes_nothing(client: TestClient, sign_in_as: SignIn) -> None:
    headers = sign_in_as("u-policy-manager")
    before = _counts()
    client.post(
        "/api/v1/policies/validate",
        headers=headers,
        json={"document": seed_policy_dict()},
    )
    assert _counts() == before


def test_validate_reports_shape_errors_inline(client: TestClient, sign_in_as: SignIn) -> None:
    response = client.post(
        "/api/v1/policies/validate",
        headers=sign_in_as("u-policy-manager"),
        json={"document": edited_policy(min_amount=50000.5)},
    )
    assert response.status_code == 200
    assert response.json()["valid"] is False


@pytest.mark.parametrize("payload", [{}, {"document": []}, {"document": "x"}, {"document": None}])
def test_validate_rejects_a_missing_or_non_object_document(
    client: TestClient, sign_in_as: SignIn, payload: dict[str, Any]
) -> None:
    response = client.post(
        "/api/v1/policies/validate", headers=sign_in_as("u-policy-manager"), json=payload
    )
    assert response.status_code == 422


@pytest.mark.parametrize(
    ("field", "value"),
    [("min_monthly_income", 25000), ("max_amount", 1500000.0), ("annual_rate", 13)],
)
def test_validate_reports_json_number_money_and_rates_inline(
    client: TestClient, sign_in_as: SignIn, field: str, value: float
) -> None:
    """api-contracts 1.2 + EP-13: a JSON number for a money/rate field is an inline error."""
    document = seed_policy_dict()
    product = document["products"][1]
    product[field] = value
    headers = sign_in_as(USER_BY_ROLE[Role.POLICY_MANAGER])
    before = _counts()
    response = client.post(
        "/api/v1/policies/validate",
        headers=headers,
        json={"document": document},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["valid"] is False
    assert {"product_code": product["code"], "field": field} in [
        {"product_code": e["product_code"], "field": e["field"]} for e in body["errors"]
    ]
    assert _counts() == before


def test_validate_reports_a_non_object_product_without_failing(
    client: TestClient, sign_in_as: SignIn
) -> None:
    document = seed_policy_dict()
    document["products"].append("VEHICLE")
    response = client.post(
        "/api/v1/policies/validate",
        headers=sign_in_as(USER_BY_ROLE[Role.POLICY_MANAGER]),
        json={"document": document},
    )
    assert response.status_code == 200
    assert response.json()["valid"] is False
