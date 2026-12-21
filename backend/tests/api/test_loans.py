"""E7-S4 AC2-AC4 / F159-F161: EP-25 loans, EP-26 loan detail, EP-27 schedule."""

import json
import re
from datetime import timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient

from src.api.routers import loans
from src.types.enums import Role
from tests.api.conftest import SignIn
from tests.factories.operations_api import (
    OPERATOR_ID,
    OTHER_APPLICANT_ID,
    OWNER_ID,
    ROLE_USERS,
    business_date,
    create_loan,
)

SCHEMAS = json.loads(
    (Path(__file__).resolve().parents[3] / "specs/design/api-contracts.schema.json").read_text()
)["components"]["schemas"]
MONEY = re.compile(r"^\d+\.\d{2}$")
LOANS = "/api/v1/loans"
ALLOWED = frozenset({Role.APPLICANT, Role.OPERATIONS, Role.ADMIN})
ROUTES = [
    (LOANS, "list"),
    (f"{LOANS}/{{loan_id}}", "detail"),
    (f"{LOANS}/{{loan_id}}/schedule", "schedule"),
]


def _keys(name: str) -> tuple[set[str], set[str]]:
    schema = SCHEMAS[name]
    return set(schema["properties"]), set(schema["required"])


def _assert_matches(item: dict[str, Any], schema_name: str) -> None:
    properties, required = _keys(schema_name)
    assert set(item) == properties
    assert required <= set(item)


def _get(client: TestClient, headers: dict[str, str], path: str) -> Any:
    return client.get(path, headers=headers)


@pytest.fixture
def ops(sign_in_as: SignIn) -> dict[str, str]:
    return sign_in_as(OPERATOR_ID)


@pytest.fixture
def owner(sign_in_as: SignIn) -> dict[str, str]:
    return sign_in_as(OWNER_ID)


def _pay(client: TestClient, ops: dict[str, str], loan_id: str, amount: str) -> None:
    response = client.post(f"{LOANS}/{loan_id}/repayments", headers=ops, json={"amount": amount})
    assert response.status_code == 201, response.text


# --- AC2: list -------------------------------------------------------------------------------


def test_f159_applicant_sees_only_own_loans_staff_see_all(
    client: TestClient, sign_in_as: SignIn, owner: dict[str, str], ops: dict[str, str]
) -> None:
    mine = create_loan("ACTIVE")
    theirs = create_loan("ACTIVE", applicant_id=OTHER_APPLICANT_ID)
    own_ids = [i["id"] for i in client.get(LOANS, headers=owner).json()["items"]]
    assert own_ids == [mine]
    for user in (OPERATOR_ID, "u-admin"):
        body = client.get(LOANS, headers=sign_in_as(user)).json()
        assert {i["id"] for i in body["items"]} == {mine, theirs}
        assert (body["total"], body["limit"], body["offset"]) == (2, 50, 0)
        _assert_matches(body["items"][0], "LoanSummary")


@pytest.mark.parametrize("role", [Role.UNDERWRITER, Role.POLICY_MANAGER])
def test_f159_list_is_403_for_underwriter_and_policy_manager(
    client: TestClient, sign_in_as: SignIn, role: Role
) -> None:
    response = client.get(LOANS, headers=sign_in_as(ROLE_USERS[role.value]))
    assert response.status_code == 403
    assert response.json()["code"] == "FORBIDDEN"


def test_list_orders_by_approved_on_descending_and_pages(
    client: TestClient, ops: dict[str, str]
) -> None:
    today = business_date()
    ids = [create_loan("ACTIVE", approved_on=today - timedelta(days=d)) for d in (5, 1, 3)]
    body = client.get(LOANS, headers=ops).json()
    assert [i["id"] for i in body["items"]] == [ids[1], ids[2], ids[0]]
    page = client.get(f"{LOANS}?limit=1&offset=1", headers=ops).json()
    assert [i["id"] for i in page["items"]] == [ids[2]]
    assert (page["total"], page["limit"], page["offset"]) == (3, 1, 1)
    assert client.get(f"{LOANS}?limit=0", headers=ops).status_code == 422


def test_list_filters_by_status_bucket_product_and_q(
    client: TestClient, ops: dict[str, str]
) -> None:
    active = create_loan("ACTIVE")
    closed = create_loan("CLOSED")
    other = create_loan("ACTIVE", applicant_id=OTHER_APPLICANT_ID)

    def ids(query: str) -> set[str]:
        body = client.get(f"{LOANS}?{query}", headers=ops).json()
        return {i["id"] for i in body["items"]}

    assert ids("status=ACTIVE") == {active, other}
    assert ids("status=ACTIVE&status=CLOSED") == {active, closed, other}
    assert ids("bucket=CURRENT") == {active, closed, other}
    assert ids("bucket=DPD_60") == set()
    assert ids("product=PERSONAL") == {active, closed, other}
    assert ids("product=VEHICLE") == set()
    assert ids(f"q={active.lower()}") == {active}
    assert ids("q=ASHA") == {active, closed}
    assert ids("q=nobody") == set()


# --- AC2: detail -----------------------------------------------------------------------------


def test_f159_detail_has_the_loan_fields_and_money_strings(
    client: TestClient, ops: dict[str, str]
) -> None:
    loan_id = create_loan("ACTIVE")
    body = client.get(f"{LOANS}/{loan_id}", headers=ops).json()
    _assert_matches(body, "LoanDetail")
    assert body["id"] == loan_id
    assert (body["approved_amount"], body["annual_rate"]) == ("100000.00", "12.00")
    assert body["state"] == "ACTIVE"
    assert body["bucket"] == "CURRENT"
    assert body["policy_version"] == 1
    assert body["closed_on"] is None
    assert body["disbursement"] is None
    for field in ("emi", "outstanding_principal", "outstanding_interest", "total_overdue",
                  "total_interest", "total_payable", "payoff_amount"):  # fmt: skip
        assert MONEY.match(body[field]), (field, body[field])
    assert body["next_due_date"] is not None


def test_detail_payoff_adds_next_instalments_interest(
    client: TestClient, ops: dict[str, str]
) -> None:
    loan_id = create_loan("ACTIVE")
    body = client.get(f"{LOANS}/{loan_id}", headers=ops).json()
    first = client.get(f"{LOANS}/{loan_id}/schedule", headers=ops).json()["instalments"][0]
    expected = Decimal(body["outstanding_principal"]) + Decimal(body["outstanding_interest"])
    assert Decimal(body["payoff_amount"]) == expected + Decimal(first["interest"])


def test_detail_of_closed_loan_has_zero_payoff(client: TestClient, ops: dict[str, str]) -> None:
    loan_id = create_loan("CLOSED")
    body = client.get(f"{LOANS}/{loan_id}", headers=ops).json()
    assert body["state"] == "CLOSED"
    assert Decimal(body["payoff_amount"]) == Decimal(body["outstanding_principal"]) + Decimal(
        body["outstanding_interest"]
    )


def test_detail_includes_the_disbursement_once_released(
    client: TestClient, ops: dict[str, str]
) -> None:
    loan_id = create_loan("APPROVED")
    released = client.post(
        f"{LOANS}/{loan_id}/disburse", headers=ops, json={"funding_source": "NEFT-STUB"}
    )
    assert released.status_code == 201, released.text
    body = client.get(f"{LOANS}/{loan_id}", headers=ops).json()
    _assert_matches(body["disbursement"], "DisbursementView")
    assert body["disbursement"]["id"] == released.json()["disbursement"]["id"]
    assert body["disbursement"]["released_amount"] == "100000.00"


# --- AC3: schedule ---------------------------------------------------------------------------


def test_f160_schedule_money_is_two_decimal_strings_and_principal_sums_exactly(
    client: TestClient, owner: dict[str, str]
) -> None:
    loan_id = create_loan("ACTIVE", amount=Decimal("100001.00"), months=7)
    body = client.get(f"{LOANS}/{loan_id}/schedule", headers=owner).json()
    _assert_matches(body, "ScheduleView")
    assert body["total_principal"] == body["approved_amount"] == "100001.00"
    assert len(body["instalments"]) == body["tenure_months"] == 7
    assert sum(Decimal(i["principal"]) for i in body["instalments"]) == Decimal("100001.00")
    assert Decimal(body["total_principal"]) + Decimal(body["total_interest"]) == Decimal(
        body["total_payable"]
    )
    for row in body["instalments"]:
        _assert_matches(row, "InstalmentView")
        assert row["payment_status"] == "UNPAID"
        assert row["overdue"] is False
        for field in ("opening_balance", "emi", "principal", "interest", "closing_balance",
                      "interest_paid", "principal_paid"):  # fmt: skip
            assert MONEY.match(row[field]), (field, row[field])
    assert [r["instalment_no"] for r in body["instalments"]] == list(range(1, 8))


def test_schedule_status_follows_amd_003(client: TestClient, ops: dict[str, str]) -> None:
    today = business_date()
    loan_id = create_loan("ACTIVE", approved_on=today - timedelta(days=75))
    rows = client.get(f"{LOANS}/{loan_id}/schedule", headers=ops).json()["instalments"]
    due = [r for r in rows if r["due_date"] < today.isoformat()]
    assert len(due) >= 2
    assert all(r["payment_status"] == "UNPAID" and r["overdue"] for r in due)
    assert not any(r["overdue"] for r in rows if r["due_date"] >= today.isoformat())
    # Allocation: due interest first (both instalments), then the oldest principal.
    amount = (
        Decimal(due[0]["interest"]) + Decimal(due[1]["interest"]) + Decimal(due[0]["principal"])
    )
    _pay(client, ops, loan_id, str(amount))
    rows = client.get(f"{LOANS}/{loan_id}/schedule", headers=ops).json()["instalments"]
    assert (rows[0]["payment_status"], rows[0]["overdue"]) == ("PAID", False)
    assert rows[0]["interest_paid"] == rows[0]["interest"]
    assert rows[0]["principal_paid"] == rows[0]["principal"]
    assert (rows[1]["payment_status"], rows[1]["overdue"]) == ("PARTIALLY_PAID", True)
    assert (rows[1]["interest_paid"], rows[1]["principal_paid"]) == (rows[1]["interest"], "0.00")


def test_schedule_of_closed_loan_reports_every_instalment_paid(
    client: TestClient, ops: dict[str, str]
) -> None:
    today = business_date()
    loan_id = create_loan("CLOSED", approved_on=today - timedelta(days=75))
    rows = client.get(f"{LOANS}/{loan_id}/schedule", headers=ops).json()["instalments"]
    assert rows
    assert all(r["payment_status"] == "PAID" and r["overdue"] is False for r in rows)


# --- AC4: ownership --------------------------------------------------------------------------


def test_f161_applicant_gets_404_for_another_applicants_loan_and_schedule(
    client: TestClient, owner: dict[str, str], ops: dict[str, str]
) -> None:
    theirs = create_loan("ACTIVE", applicant_id=OTHER_APPLICANT_ID)
    missing = client.get(f"{LOANS}/LN-999999", headers=owner)
    assert missing.status_code == 404
    for path in (f"{LOANS}/{theirs}", f"{LOANS}/{theirs}/schedule"):
        response = client.get(path, headers=owner)
        assert response.status_code == 404
        assert response.json()["code"] == missing.json()["code"] == "NOT_FOUND"
        assert client.get(path, headers=ops).status_code == 200


def test_missing_loan_is_404_for_staff(client: TestClient, ops: dict[str, str]) -> None:
    assert client.get(f"{LOANS}/LN-999999", headers=ops).status_code == 404
    assert client.get(f"{LOANS}/LN-999999/schedule", headers=ops).status_code == 404


# --- Rule 2: every route enforces roles and honours dependency overrides --------------------


def _loan_routes() -> list[tuple[str, str]]:
    return sorted(
        (method, route.path)
        for route in loans.router.routes
        if isinstance(route, APIRoute)
        for method in route.methods or ()
    )


def test_every_loans_route_is_covered_by_this_module() -> None:
    assert _loan_routes() == sorted(("GET", path) for path, _ in ROUTES)


@pytest.mark.parametrize(("path", "_name"), ROUTES)
@pytest.mark.parametrize("role", [r for r in Role if r not in ALLOWED])
def test_every_loans_route_is_403_outside_the_role_matrix(
    client: TestClient, sign_in_as: SignIn, path: str, _name: str, role: Role
) -> None:
    loan_id = create_loan("ACTIVE")
    response = client.get(path.format(loan_id=loan_id), headers=sign_in_as(ROLE_USERS[role.value]))
    assert response.status_code == 403
    assert set(response.json()["details"]["required_roles"]) == {r.value for r in ALLOWED}


@pytest.mark.parametrize(("path", "_name"), ROUTES)
def test_every_loans_route_is_401_without_a_token(
    client: TestClient, path: str, _name: str
) -> None:
    assert client.get(path.format(loan_id="LN-000001")).status_code == 401
