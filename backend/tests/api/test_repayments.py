"""E8-S4 AC2 / F181, F182: EP-29 POST /api/v1/loans/{loan_id}/repayments."""

from decimal import Decimal
from typing import Any

import pytest
from fastapi.testclient import TestClient

from src.repository import database
from src.repository.models.loan import Loan
from tests.api.conftest import SignIn
from tests.factories.operations_api import (
    OPERATOR_ID,
    OTHER_APPLICANT_ID,
    OWNER_ID,
    ROLE_USERS,
    audit_rows,
    business_date,
    create_loan,
    row_counts,
)

EMI = "8884.88"  # 100000.00 at 12% over 12 months
EVERYTHING_OWED = "101000.00"  # first month's interest plus the whole principal
RESULT_FIELDS = {
    "repayment", "outstanding_principal", "outstanding_interest", "dpd", "bucket",
    "loan_state", "next_due_date", "total_overdue",
}  # fmt: skip


def _repay(client: TestClient, headers: dict[str, str], loan_id: str, body: Any) -> Any:
    return client.post(f"/api/v1/loans/{loan_id}/repayments", headers=headers, json=body)


def _stored(loan_id: str) -> Loan:
    with database.SessionLocal() as session:
        loan = session.get(Loan, loan_id)
        assert loan is not None
        return loan


def test_ac2_applicant_repays_own_loan_and_gets_allocation_balances_and_bucket(
    client: TestClient, sign_in_as: SignIn
) -> None:
    loan_id = create_loan("ACTIVE")
    response = _repay(client, sign_in_as(OWNER_ID), loan_id, {"amount": EMI})
    assert response.status_code == 201, response.text
    body = response.json()
    assert set(body) == RESULT_FIELDS
    repayment = body["repayment"]
    assert repayment["loan_id"] == loan_id
    assert repayment["amount"] == EMI
    assert (repayment["posted_by"], repayment["posted_by_role"]) == (OWNER_ID, "APPLICANT")
    assert repayment["interest_allocated"] == "1000.00"
    assert repayment["principal_allocated"] == "7884.88"
    assert repayment["excess_to_principal"] == "0.00"
    assert repayment["business_date"] == business_date().isoformat()
    assert body["outstanding_principal"] == "92115.12"
    assert (body["outstanding_interest"], body["total_overdue"]) == ("0.00", "0.00")
    assert (body["dpd"], body["bucket"], body["loan_state"]) == (0, "CURRENT", "ACTIVE")
    assert body["next_due_date"] is not None
    stored = _stored(loan_id)
    assert stored.outstanding_principal == Decimal(body["outstanding_principal"])
    assert [row["entity_id"] for row in audit_rows("REPAYMENT_POSTED")] == [loan_id]


def test_ac2_operations_may_repay_any_applicants_loan(
    client: TestClient, sign_in_as: SignIn
) -> None:
    loan_id = create_loan("ACTIVE", applicant_id=OTHER_APPLICANT_ID)
    response = _repay(client, sign_in_as(OPERATOR_ID), loan_id, {"amount": "10.00"})
    assert response.status_code == 201, response.text
    assert response.json()["repayment"]["posted_by_role"] == "OPERATIONS"


def test_ac2_paying_everything_owed_closes_the_loan(client: TestClient, sign_in_as: SignIn) -> None:
    loan_id = create_loan("ACTIVE")
    response = _repay(client, sign_in_as(OPERATOR_ID), loan_id, {"amount": EVERYTHING_OWED})
    assert response.status_code == 201, response.text
    body = response.json()
    assert (body["loan_state"], body["outstanding_principal"]) == ("CLOSED", "0.00")
    assert body["next_due_date"] is None
    assert [row["entity_id"] for row in audit_rows("LOAN_CLOSED")] == [loan_id]


def test_f182_another_applicants_loan_is_404_and_nothing_is_written(
    client: TestClient, sign_in_as: SignIn
) -> None:
    loan_id, headers = create_loan("ACTIVE"), sign_in_as(OTHER_APPLICANT_ID)
    before = row_counts()
    response = _repay(client, headers, loan_id, {"amount": "10.00"})
    assert response.status_code == 404
    assert response.json()["code"] == "NOT_FOUND"
    assert response.json()["message"] == "Loan not found"
    assert row_counts() == before


@pytest.mark.parametrize("user_id", [OPERATOR_ID, OWNER_ID])
def test_ac2_unknown_loan_is_404(client: TestClient, sign_in_as: SignIn, user_id: str) -> None:
    response = _repay(client, sign_in_as(user_id), "LN-999999", {"amount": "10.00"})
    assert response.status_code == 404
    assert response.json()["message"] == "Loan not found"


@pytest.mark.parametrize(
    "body",
    [
        {"amount": 8884.88},
        {"amount": 100},
        {"amount": True},
        {"amount": None},
        {"amount": "0"},
        {"amount": "0.00"},
        {"amount": "-5.00"},
        {"amount": "1.234"},
        {"amount": "abc"},
        {"amount": "1e3"},
        {"amount": " 10.00"},
        {"amount": "10.00", "posted_by": OWNER_ID},
        {},
    ],
)
def test_ac2_invalid_amounts_return_422_and_write_nothing(
    client: TestClient, sign_in_as: SignIn, body: dict[str, Any]
) -> None:
    loan_id, headers = create_loan("ACTIVE"), sign_in_as(OPERATOR_ID)
    before = row_counts()
    response = _repay(client, headers, loan_id, body)
    assert response.status_code == 422
    assert response.json()["code"] == "VALIDATION_ERROR"
    assert row_counts() == before


def test_ac2_json_number_error_names_the_amount_field(
    client: TestClient, sign_in_as: SignIn
) -> None:
    response = _repay(client, sign_in_as(OPERATOR_ID), create_loan("ACTIVE"), {"amount": 8884.88})
    assert [error["field"] for error in response.json()["details"]["errors"]] == ["amount"]


def test_ac2_more_than_is_owed_returns_422(client: TestClient, sign_in_as: SignIn) -> None:
    loan_id, headers = create_loan("ACTIVE"), sign_in_as(OPERATOR_ID)
    before = row_counts()
    response = _repay(client, headers, loan_id, {"amount": "101000.01"})
    assert response.status_code == 422
    assert response.json()["code"] == "VALIDATION_ERROR"
    assert row_counts() == before


@pytest.mark.parametrize("state", ["APPROVED", "CLOSED"])
def test_ac2_loan_that_is_not_active_returns_409(
    client: TestClient, sign_in_as: SignIn, state: str
) -> None:
    response = _repay(client, sign_in_as(OWNER_ID), create_loan(state), {"amount": "10.00"})
    assert response.status_code == 409
    assert response.json()["code"] == "INVALID_STATE"


@pytest.mark.parametrize("role", ["UNDERWRITER", "POLICY_MANAGER", "ADMIN"])
def test_ac2_other_roles_are_forbidden(client: TestClient, sign_in_as: SignIn, role: str) -> None:
    loan_id, headers = create_loan("ACTIVE"), sign_in_as(ROLE_USERS[role])
    before = row_counts()
    response = _repay(client, headers, loan_id, {"amount": "10.00"})
    assert response.status_code == 403
    assert response.json()["code"] == "FORBIDDEN"
    assert response.json()["details"] == {"required_roles": ["OPERATIONS", "APPLICANT"]}
    assert row_counts() == before


def test_ac2_unauthenticated_caller_gets_401(client: TestClient) -> None:
    response = _repay(client, {}, "LN-000001", {"amount": "10.00"})
    assert response.status_code == 401
    assert response.json()["code"] == "UNAUTHENTICATED"
