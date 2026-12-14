"""E8-S4 AC1 / F180 and AC5 / F185: EP-30 pending disbursements and EP-31 disburse."""

import re
from datetime import timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient

from tests.api.conftest import SignIn
from tests.factories.operations_api import (
    OPERATOR_ID,
    ROLE_USERS,
    audit_rows,
    business_date,
    create_loan,
    row_counts,
)

PENDING = "/api/v1/disbursements/pending"
MONEY = re.compile(r"^\d+\.\d{2}$")
LOAN_SUMMARY_FIELDS = {
    "id", "application_id", "applicant_id", "applicant_name", "product_code", "product_name",
    "approved_amount", "annual_rate", "tenure_months", "emi", "outstanding_principal",
    "outstanding_interest", "dpd", "bucket", "state", "approved_on", "disbursed_on",
    "next_due_date", "total_overdue",
}  # fmt: skip
REFUSED_ROLES = ["APPLICANT", "UNDERWRITER", "POLICY_MANAGER", "ADMIN"]


def _disburse(client: TestClient, headers: dict[str, str], loan_id: str, body: Any) -> Any:
    return client.post(f"/api/v1/loans/{loan_id}/disburse", headers=headers, json=body)


@pytest.fixture
def ops(sign_in_as: SignIn) -> dict[str, str]:
    return sign_in_as(OPERATOR_ID)


def test_ac1_pending_lists_only_approved_loans_oldest_approval_first(
    client: TestClient, ops: dict[str, str]
) -> None:
    today = business_date()
    newer = create_loan(approved_on=today)
    create_loan("ACTIVE")
    create_loan("CLOSED")
    older = create_loan(approved_on=today - timedelta(days=3))
    body = client.get(PENDING, headers=ops).json()
    assert [item["id"] for item in body["items"]] == [older, newer]
    assert (body["total"], body["limit"], body["offset"]) == (2, 50, 0)
    item = body["items"][1]
    assert set(item) == LOAN_SUMMARY_FIELDS
    assert item["state"] == "APPROVED"
    assert item["disbursed_on"] is None
    assert item["applicant_name"] == "Asha Verma"
    assert item["approved_amount"] == "100000.00"
    assert item["annual_rate"] == "12.00"
    for field in ("emi", "outstanding_principal", "outstanding_interest", "total_overdue"):
        assert MONEY.match(item[field]), (field, item[field])


def test_ac1_pending_honours_limit_and_offset(client: TestClient, ops: dict[str, str]) -> None:
    today = business_date()
    ids = [create_loan(approved_on=today - timedelta(days=days)) for days in (3, 2, 1)]
    body = client.get(f"{PENDING}?limit=1&offset=1", headers=ops).json()
    assert [item["id"] for item in body["items"]] == [ids[1]]
    assert (body["total"], body["limit"], body["offset"]) == (3, 1, 1)


@pytest.mark.parametrize("query", ["limit=0", "limit=201", "offset=-1", "limit=ten"])
def test_ac1_pending_rejects_bad_paging(
    client: TestClient, ops: dict[str, str], query: str
) -> None:
    response = client.get(f"{PENDING}?{query}", headers=ops)
    assert response.status_code == 422
    assert response.json()["code"] == "VALIDATION_ERROR"


def test_ac1_disburse_returns_201_with_the_disbursement_record(
    client: TestClient, ops: dict[str, str]
) -> None:
    loan_id = create_loan()
    response = _disburse(client, ops, loan_id, {"funding_source": "RTGS-STUB"})
    assert response.status_code == 201, response.text
    body = response.json()
    assert set(body) == {"disbursement", "loan_state", "application_state"}
    record = body["disbursement"]
    assert record["loan_id"] == loan_id
    assert record["released_amount"] == "100000.00"
    assert record["funding_source"] == "RTGS-STUB"
    assert record["operator_id"] == OPERATOR_ID
    assert record["reference"].startswith("RTGS-STUB-")
    assert record["business_date"] == business_date().isoformat()
    assert (body["loan_state"], body["application_state"]) == ("ACTIVE", "ACTIVE")
    assert [row["entity_id"] for row in audit_rows("LOAN_DISBURSED")] == [loan_id]
    assert client.get(PENDING, headers=ops).json()["items"] == []


@pytest.mark.parametrize("source", ["NEFT-STUB", "RTGS-STUB", "IMPS-STUB"])
def test_ac1_every_stub_funding_source_disburses(
    client: TestClient, ops: dict[str, str], source: str
) -> None:
    response = _disburse(client, ops, create_loan(), {"funding_source": source})
    assert response.status_code == 201
    assert response.json()["disbursement"]["funding_source"] == source


def test_ac1_explicit_amount_equal_to_the_approved_amount_is_accepted(
    client: TestClient, ops: dict[str, str]
) -> None:
    body = {"funding_source": "NEFT-STUB", "amount": "100000"}
    response = _disburse(client, ops, create_loan(), body)
    assert response.status_code == 201, response.text


def test_ac1_second_disburse_returns_409_and_writes_nothing(
    client: TestClient, ops: dict[str, str]
) -> None:
    loan_id = create_loan()
    assert _disburse(client, ops, loan_id, {"funding_source": "NEFT-STUB"}).status_code == 201
    before = row_counts()
    response = _disburse(client, ops, loan_id, {"funding_source": "NEFT-STUB"})
    assert response.status_code == 409
    assert response.json()["code"] == "INVALID_STATE"
    assert row_counts() == before


def test_ac1_unknown_loan_returns_404(client: TestClient, ops: dict[str, str]) -> None:
    response = _disburse(client, ops, "LN-999999", {"funding_source": "NEFT-STUB"})
    assert response.status_code == 404
    assert response.json()["code"] == "NOT_FOUND"


@pytest.mark.parametrize(
    "body",
    [
        {"funding_source": "CASH"},
        {},
        {"funding_source": None},
        {"funding_source": "NEFT-STUB", "amount": "99999.99"},
        {"funding_source": "NEFT-STUB", "amount": 100000},
        {"funding_source": "NEFT-STUB", "amount": "100000.001"},
        {"funding_source": "NEFT-STUB", "operator_id": "u-admin"},
    ],
)
def test_ac1_invalid_disburse_bodies_return_422_and_write_nothing(
    client: TestClient, ops: dict[str, str], body: dict[str, Any]
) -> None:
    loan_id = create_loan()
    before = row_counts()
    response = _disburse(client, ops, loan_id, body)
    assert response.status_code == 422
    assert response.json()["code"] == "VALIDATION_ERROR"
    assert row_counts() == before
    assert [item["id"] for item in client.get(PENDING, headers=ops).json()["items"]] == [loan_id]


@pytest.mark.parametrize("role", REFUSED_ROLES)
def test_ac5_disburse_is_forbidden_for_other_roles(
    client: TestClient, sign_in_as: SignIn, role: str
) -> None:
    loan_id, headers = create_loan(), sign_in_as(ROLE_USERS[role])
    before = row_counts()
    response = _disburse(client, headers, loan_id, {"funding_source": "NEFT-STUB"})
    assert response.status_code == 403
    assert response.json()["code"] == "FORBIDDEN"
    assert response.json()["details"] == {"required_roles": ["OPERATIONS"]}
    assert row_counts() == before


@pytest.mark.parametrize("role", REFUSED_ROLES)
def test_ac1_pending_is_forbidden_for_other_roles(
    client: TestClient, sign_in_as: SignIn, role: str
) -> None:
    response = client.get(PENDING, headers=sign_in_as(ROLE_USERS[role]))
    assert response.status_code == 403
    assert response.json()["code"] == "FORBIDDEN"


def test_unauthenticated_callers_get_401(client: TestClient) -> None:
    assert client.get(PENDING).status_code == 401
    response = _disburse(client, {}, "LN-000001", {"funding_source": "NEFT-STUB"})
    assert response.status_code == 401
    assert response.json()["code"] == "UNAUTHENTICATED"
