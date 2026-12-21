"""E8-S4 AC4 / F184 and AC5 / F185: EP-08 POST /api/v1/operations/eod (OPERATIONS only).

Also pins the role matrix of every E8-S4 route (learned Rule 2): each route of the
disbursement, repayment, operations and business-date routers is called with every role.
"""

import re
from datetime import timedelta
from typing import Any

import pytest
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient
from sqlalchemy import select

from src.api.routers import business_date, disbursements, operations, repayments
from src.repository import database
from src.repository.models.loan import Instalment
from tests.api.conftest import SignIn
from tests.factories.operations_api import OPERATOR_ID, ROLE_USERS, audit_rows, create_loan
from tests.factories.operations_api import business_date as current_business_date

EOD = "/api/v1/operations/eod"
TIMESTAMP = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d+)?Z?$")
EMPTY_COUNTS = {"CURRENT": 0, "DPD_30": 0, "DPD_60": 0, "DPD_90": 0, "NPA": 0}


def _first_due_date(loan_id: str) -> Any:
    with database.SessionLocal() as session:
        return session.scalars(
            select(Instalment.due_date).where(
                Instalment.loan_id == loan_id, Instalment.instalment_no == 1
            )
        ).one()


def test_ac4_eod_without_loans_returns_the_summary_and_records_the_run(
    client: TestClient, sign_in_as: SignIn
) -> None:
    ops = sign_in_as(OPERATOR_ID)
    response = client.post(EOD, headers=ops)
    assert response.status_code == 200, response.text
    body = response.json()
    today = current_business_date().isoformat()
    assert set(body) == {
        "business_date", "loans_processed", "bucket_changes", "changes",
        "counts_by_bucket", "last_eod_run_at",
    }  # fmt: skip
    assert body["business_date"] == today
    assert (body["loans_processed"], body["bucket_changes"], body["changes"]) == (0, 0, [])
    assert body["counts_by_bucket"] == EMPTY_COUNTS
    assert TIMESTAMP.match(body["last_eod_run_at"])
    clock = client.get("/api/v1/business-date", headers=ops).json()
    assert clock["last_eod_business_date"] == today
    assert [row["actor_id"] for row in audit_rows("EOD_RUN")] == [OPERATOR_ID]


def test_ac4_eod_rebuckets_active_loans_only(client: TestClient, sign_in_as: SignIn) -> None:
    today = current_business_date()
    overdue = create_loan("ACTIVE", approved_on=today - timedelta(days=70))
    create_loan("ACTIVE")
    create_loan("APPROVED", approved_on=today - timedelta(days=70))
    create_loan("CLOSED", approved_on=today - timedelta(days=70))
    body = client.post(EOD, headers=sign_in_as(OPERATOR_ID)).json()
    dpd = (today - _first_due_date(overdue)).days
    assert 31 <= dpd <= 60
    assert body["loans_processed"] == 2
    assert body["bucket_changes"] == 1
    assert body["changes"] == [
        {"loan_id": overdue, "from_bucket": "CURRENT", "to_bucket": "DPD_60", "dpd": dpd}
    ]
    assert body["counts_by_bucket"] == {**EMPTY_COUNTS, "CURRENT": 1, "DPD_60": 1}
    again = client.post(EOD, headers=sign_in_as(OPERATOR_ID)).json()
    assert (again["loans_processed"], again["bucket_changes"]) == (2, 0)
    assert again["counts_by_bucket"] == body["counts_by_bucket"]


@pytest.mark.parametrize("role", ["APPLICANT", "UNDERWRITER", "POLICY_MANAGER", "ADMIN"])
def test_ac5_eod_is_forbidden_for_other_roles_and_records_nothing(
    client: TestClient, sign_in_as: SignIn, role: str
) -> None:
    headers = sign_in_as(ROLE_USERS[role])
    response = client.post(EOD, headers=headers)
    assert response.status_code == 403
    assert response.json()["code"] == "FORBIDDEN"
    assert response.json()["details"] == {"required_roles": ["OPERATIONS"]}
    assert client.get("/api/v1/business-date", headers=headers).json()["last_eod_run_at"] is None
    assert audit_rows("EOD_RUN") == []


def test_ac4_unauthenticated_caller_gets_401(client: TestClient) -> None:
    response = client.post(EOD)
    assert response.status_code == 401
    assert response.json()["code"] == "UNAUTHENTICATED"


# Rule 2: the EP matrix (api-contracts section 4) holds on every route of the E8-S4 routers.
ALLOWED_ROLES: dict[tuple[str, str], set[str]] = {
    ("GET", "/api/v1/disbursements/pending"): {"OPERATIONS"},
    ("POST", "/api/v1/loans/{loan_id}/disburse"): {"OPERATIONS"},
    ("POST", "/api/v1/loans/{loan_id}/repayments"): {"OPERATIONS", "APPLICANT"},
    ("POST", "/api/v1/operations/eod"): {"OPERATIONS"},
    ("POST", "/api/v1/business-date/advance"): {"OPERATIONS", "ADMIN"},
    ("GET", "/api/v1/business-date"): set(ROLE_USERS),
}
BODIES: dict[str, dict[str, Any]] = {
    "/api/v1/loans/{loan_id}/disburse": {"funding_source": "NEFT-STUB"},
    "/api/v1/loans/{loan_id}/repayments": {"amount": "10.00"},
    "/api/v1/business-date/advance": {"days": 1},
}
E8_S4_ROUTES = sorted(
    (method, route.path)
    for module in (disbursements, repayments, operations, business_date)
    for route in module.router.routes
    if isinstance(route, APIRoute)
    for method in route.methods or ()
)


def test_every_e8_s4_route_has_a_matrix_entry() -> None:
    assert sorted(ALLOWED_ROLES) == E8_S4_ROUTES


@pytest.mark.parametrize(("method", "path"), E8_S4_ROUTES)
def test_every_e8_s4_route_enforces_its_role_matrix(
    client: TestClient, sign_in_as: SignIn, method: str, path: str
) -> None:
    url = path.replace("{loan_id}", "LN-999999")
    body = BODIES.get(path)
    assert client.request(method, url, json=body).status_code == 401
    for role, user_id in ROLE_USERS.items():
        response = client.request(method, url, headers=sign_in_as(user_id), json=body)
        allowed = role in ALLOWED_ROLES[(method, path)]
        assert (response.status_code != 403) is allowed, (role, response.status_code)
        assert response.status_code != 401


def test_every_e8_s4_operation_is_published_in_openapi(client: TestClient) -> None:
    paths = client.get("/openapi.json").json()["paths"]
    published = {(method.upper(), path) for path, ops in paths.items() for method in ops}
    assert set(ALLOWED_ROLES) <= published


def test_eod_refreshes_outstanding_interest_and_payoff_of_overdue_loans(
    client: TestClient, sign_in_as: SignIn
) -> None:
    today = current_business_date()
    overdue = create_loan("ACTIVE", approved_on=today - timedelta(days=70))
    ops = sign_in_as(OPERATOR_ID)
    assert (
        client.get(f"/api/v1/loans/{overdue}", headers=ops).json()["outstanding_interest"] == "0.00"
    )
    client.post(EOD, headers=ops)
    detail = client.get(f"/api/v1/loans/{overdue}", headers=ops).json()
    assert detail["outstanding_interest"] != "0.00"
    listed = client.get("/api/v1/loans", headers=ops).json()["items"]
    assert [i["outstanding_interest"] for i in listed if i["id"] == overdue] == [
        detail["outstanding_interest"]
    ]
    assert detail["payoff_amount"] > detail["outstanding_principal"]
