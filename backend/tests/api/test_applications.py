"""EP-15..EP-17 (E5-S5): submission shape, income rejection, masking, logs, role guards."""

import logging
from decimal import Decimal
from typing import Any

import pytest
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient
from sqlalchemy import text

from src.api.routers.applications import router
from src.repository import database
from src.types.enums import Role
from tests.api.conftest import SignIn
from tests.conftest import LogCapture
from tests.factories.applications_api import (
    APPLICANT_1,
    APPLICATIONS,
    R_INC_01_MESSAGE,
    RAW_AADHAAR,
    RAW_AADHAAR_SPACED,
    RAW_PAN,
    submit,
    submit_body,
    total,
)
from tests.factories.policy import edited_policy

RAW_VALUES = (RAW_PAN, RAW_PAN.lower(), RAW_AADHAAR, RAW_AADHAAR_SPACED)
MALFORMED_PAN = "ABCDE12345"
USER_OF_ROLE = {
    Role.APPLICANT: APPLICANT_1,
    Role.POLICY_MANAGER: "u-policy-manager",
    Role.UNDERWRITER: "u-underwriter",
    Role.OPERATIONS: "u-operations",
    Role.ADMIN: "u-admin",
}
READERS = {Role.APPLICANT, Role.UNDERWRITER, Role.ADMIN}
ALLOWED_ROLES = {
    ("POST", APPLICATIONS): {Role.APPLICANT},
    ("GET", APPLICATIONS): READERS,
    ("GET", APPLICATIONS + "/{application_id}"): READERS,
}
DISALLOWED = [
    (method, path, role)
    for (method, path), allowed in sorted(ALLOWED_ROLES.items())
    for role in Role
    if role not in allowed
]


def _active_policy(client: TestClient, sign_in_as: SignIn) -> dict[str, Any]:
    response = client.get("/api/v1/policies/active", headers=sign_in_as("u-policy-manager"))
    assert response.status_code == 200
    policy: dict[str, Any] = response.json()
    return policy


def test_ac1_submit_returns_201_detail_pinned_to_the_active_policy(
    client: TestClient, sign_in_as: SignIn
) -> None:
    active = _active_policy(client, sign_in_as)
    response = client.post(APPLICATIONS, headers=sign_in_as(APPLICANT_1), json=submit_body())
    assert response.status_code == 201
    body = response.json()
    assert response.headers["Location"] == f"{APPLICATIONS}/{body['id']}"
    assert body["applicant_id"] == APPLICANT_1
    assert body["product_code"] == "PERSONAL"
    assert (body["amount"], body["declared_monthly_income"]) == ("500000.00", "120000.00")
    assert body["policy_version"] == active["version"]
    assert body["decision"]["policy_version"] == active["version"]
    assert {"outcome", "reason_codes", "customer_messages"} <= set(body["decision"])
    product = next(p for p in active["document"]["products"] if p["code"] == "PERSONAL")
    required = [d["document_type"] for d in product["required_documents"]]
    assert [d["document_type"] for d in body["documents"]] == required
    assert all(d["status"] == "PENDING" for d in body["documents"])
    assert (body["score"], body["bureau_flags"], body["override"]) == (None, None, None)


def test_ac1_application_keeps_its_version_after_a_newer_publish(
    client: TestClient, sign_in_as: SignIn
) -> None:
    applicant = sign_in_as(APPLICANT_1)
    first = submit(client, applicant)
    published = client.post(
        "/api/v1/policies",
        headers=sign_in_as("u-policy-manager"),
        json={"document": edited_policy(annual_rate="14.00"), "change_note": "Rate"},
    )
    assert published.status_code == 201
    second = submit(client, applicant)
    assert second["policy_version"] == published.json()["version"] != first["policy_version"]
    reread = client.get(f"{APPLICATIONS}/{first['id']}", headers=applicant).json()
    assert (reread["policy_version"], reread["annual_rate"]) == (first["policy_version"], "13.50")


def test_ac2_below_minimum_income_is_policy_violation_and_persists_nothing(
    client: TestClient, sign_in_as: SignIn
) -> None:
    applicant, staff = sign_in_as(APPLICANT_1), sign_in_as("u-underwriter")
    before = (total(client, applicant), total(client, staff))
    response = client.post(
        APPLICATIONS,
        headers=applicant,
        json=submit_body(declared_monthly_income=str(Decimal("25000.00") - Decimal("0.01"))),
    )
    assert response.status_code == 422
    assert response.json() == {
        "code": "POLICY_VIOLATION",
        "message": "Policy violation",
        "details": {"reason_codes": ["R-INC-01"], "customer_messages": [R_INC_01_MESSAGE]},
    }
    assert (total(client, applicant), total(client, staff)) == before


def test_ac5_responses_show_pan_and_aadhaar_masked(client: TestClient, sign_in_as: SignIn) -> None:
    applicant = sign_in_as(APPLICANT_1)
    response = client.post(
        APPLICATIONS, headers=applicant, json=submit_body(pan=RAW_PAN, aadhaar=RAW_AADHAAR)
    )
    body = response.json()
    assert (body["pan_masked"], body["aadhaar_masked"]) == ("XXXXX1234X", "XXXX XXXX 9012")
    reads = [
        client.get(f"{APPLICATIONS}/{body['id']}", headers=headers)
        for headers in (applicant, sign_in_as("u-underwriter"), sign_in_as("u-admin"))
    ]
    reads.append(client.get(APPLICATIONS, headers=applicant, params={"limit": 200}))
    for read in [response, *reads]:
        assert read.status_code in (200, 201)
        assert not any(raw in read.text for raw in RAW_VALUES)
    assert all(read.json().get("pan_masked", "XXXXX1234X") == "XXXXX1234X" for read in reads)


def test_ac5_lower_case_pan_and_spaced_aadhaar_are_normalised_then_masked(
    client: TestClient, sign_in_as: SignIn
) -> None:
    body = submit(client, sign_in_as(APPLICANT_1), pan="abcde1234f", aadhaar=RAW_AADHAAR_SPACED)
    assert (body["pan_masked"], body["aadhaar_masked"]) == ("XXXXX1234X", "XXXX XXXX 9012")


@pytest.fixture
def debug_log_level(monkeypatch: pytest.MonkeyPatch) -> None:
    """Every logger emits during the test, so the scan covers DEBUG lines too."""
    monkeypatch.setenv("LOG_LEVEL", "DEBUG")


@pytest.mark.usefixtures("debug_log_level")
def test_ac5_submission_logs_and_audit_rows_contain_no_raw_pan_or_aadhaar(
    client: TestClient, sign_in_as: SignIn, logs: LogCapture
) -> None:
    applicant = sign_in_as(APPLICANT_1)
    assert logging.getLogger().level == logging.DEBUG
    submit(client, applicant, pan=RAW_PAN, aadhaar=RAW_AADHAAR)
    submit(client, applicant, pan=RAW_PAN.lower(), aadhaar=RAW_AADHAAR_SPACED)
    malformed = client.post(APPLICATIONS, headers=applicant, json=submit_body(pan=MALFORMED_PAN))
    assert malformed.status_code == 422
    assert MALFORMED_PAN not in malformed.text
    posted = [
        record["status"]
        for record in logs.records()
        if record.get("method") == "POST" and record.get("path") == APPLICATIONS
    ]
    assert posted == [201, 201, 422]
    for raw in (*RAW_VALUES, MALFORMED_PAN):
        assert raw not in logs.text()
    with database.SessionLocal() as session:
        rows = session.execute(text("SELECT * FROM audit_log")).all()
    assert rows
    assert not any(raw in str(row) for row in rows for raw in RAW_VALUES)


def test_router_exposes_exactly_the_guarded_routes() -> None:
    routes = {
        (method, route.path)
        for route in router.routes
        if isinstance(route, APIRoute)
        for method in route.methods or ()
    }
    assert routes == set(ALLOWED_ROLES)


@pytest.mark.parametrize(("method", "path"), sorted(ALLOWED_ROLES))
def test_every_route_needs_a_token(client: TestClient, method: str, path: str) -> None:
    response = client.request(method, path.format(application_id="APP-000001"), json=submit_body())
    assert response.status_code == 401
    assert response.json()["code"] == "UNAUTHENTICATED"


@pytest.mark.parametrize(("method", "path", "role"), DISALLOWED)
def test_every_route_refuses_roles_outside_its_list(
    client: TestClient, sign_in_as: SignIn, method: str, path: str, role: Role
) -> None:
    staff_before = total(client, sign_in_as("u-underwriter"))
    response = client.request(
        method,
        path.format(application_id="APP-000001"),
        headers=sign_in_as(USER_OF_ROLE[role]),
        json=submit_body(),
    )
    assert response.status_code == 403
    assert response.json()["code"] == "FORBIDDEN"
    assert total(client, sign_in_as("u-underwriter")) == staff_before
