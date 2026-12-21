"""E8-S4 AC3 / F183: EP-07 POST /api/v1/business-date/advance (OPERATIONS, ADMIN)."""

import json
from datetime import timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient

from tests.api.conftest import SignIn
from tests.factories.operations_api import OPERATOR_ID, ROLE_USERS, audit_rows, business_date

ADVANCE = "/api/v1/business-date/advance"
ACTION = "BUSINESS_DATE_ADVANCED"


def _advance(client: TestClient, headers: dict[str, str], body: Any) -> Any:
    return client.post(ADVANCE, headers=headers, json=body)


@pytest.mark.parametrize(("role", "days"), [("OPERATIONS", 1), ("ADMIN", 2), ("OPERATIONS", 31)])
def test_ac3_advance_returns_the_new_business_date(
    client: TestClient, sign_in_as: SignIn, role: str, days: int
) -> None:
    start = business_date()
    response = _advance(client, sign_in_as(ROLE_USERS[role]), {"days": days})
    assert response.status_code == 200, response.text
    assert response.json() == {
        "business_date": (start + timedelta(days=days)).isoformat(),
        "last_eod_business_date": None,
        "last_eod_run_at": None,
    }
    assert business_date() == start + timedelta(days=days)


def test_ac3_upper_boundary_of_366_days_is_accepted(client: TestClient, sign_in_as: SignIn) -> None:
    start = business_date()
    response = _advance(client, sign_in_as(OPERATOR_ID), {"days": 366})
    assert response.status_code == 200
    assert response.json()["business_date"] == (start + timedelta(days=366)).isoformat()


def test_ac3_each_advance_writes_exactly_one_audit_row(
    client: TestClient, sign_in_as: SignIn
) -> None:
    start = business_date()
    after = start + timedelta(days=5)
    assert _advance(client, sign_in_as("u-admin"), {"days": 5}).status_code == 200
    rows = audit_rows(ACTION)
    assert len(rows) == 1
    row = rows[0]
    assert (row["actor_id"], row["actor_role"]) == ("u-admin", "ADMIN")
    assert (row["entity"], row["entity_id"]) == ("business_date", after.isoformat())
    assert json.loads(str(row["changes"])) == {
        "before": {"business_date": start.isoformat()},
        "after": {"business_date": after.isoformat()},
    }
    assert start.isoformat() in str(row["summary"])
    assert after.isoformat() in str(row["summary"])
    assert _advance(client, sign_in_as(OPERATOR_ID), {"days": 1}).status_code == 200
    assert len(audit_rows(ACTION)) == 2


@pytest.mark.parametrize(
    "body",
    [
        {"days": 0},
        {"days": -1},
        {"days": 367},
        {"days": 1.5},
        {"days": 1.0},
        {"days": "3"},
        {"days": "1.0"},
        {"days": None},
        {"days": True},
        {"days": 1, "reason": "month end"},
        {},
    ],
)
def test_ac3_invalid_days_return_422_and_leave_the_date_alone(
    client: TestClient, sign_in_as: SignIn, body: dict[str, Any]
) -> None:
    start = business_date()
    response = _advance(client, sign_in_as(OPERATOR_ID), body)
    assert response.status_code == 422
    assert response.json()["code"] == "VALIDATION_ERROR"
    assert business_date() == start
    assert audit_rows(ACTION) == []


@pytest.mark.parametrize("role", ["APPLICANT", "UNDERWRITER", "POLICY_MANAGER"])
def test_ac3_other_roles_are_forbidden_and_nothing_moves(
    client: TestClient, sign_in_as: SignIn, role: str
) -> None:
    start = business_date()
    response = _advance(client, sign_in_as(ROLE_USERS[role]), {"days": 1})
    assert response.status_code == 403
    assert response.json()["code"] == "FORBIDDEN"
    assert response.json()["details"] == {"required_roles": ["OPERATIONS", "ADMIN"]}
    assert business_date() == start
    assert audit_rows(ACTION) == []


def test_ac3_unauthenticated_caller_gets_401(client: TestClient) -> None:
    response = _advance(client, {}, {"days": 1})
    assert response.status_code == 401
    assert response.json()["code"] == "UNAUTHENTICATED"
