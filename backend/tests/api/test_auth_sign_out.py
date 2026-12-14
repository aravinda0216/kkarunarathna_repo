"""E2-S4 / EP-04: sign-out over HTTP, and the sign-in audit trail (split from test_auth.py)."""

import hashlib
from typing import Any

from fastapi.testclient import TestClient
from sqlalchemy import text

from src.repository import database
from tests.api.conftest import SignIn
from tests.api.test_auth import _assert_unauthenticated

# ---- EP-04 POST /auth/sign-out ---------------------------------------------------------


def test_sign_out_requires_a_valid_token(client: TestClient) -> None:
    _assert_unauthenticated(client.post("/api/v1/auth/sign-out"))
    _assert_unauthenticated(
        client.post("/api/v1/auth/sign-out", headers={"Authorization": "Bearer bogus"})
    )


def test_sign_out_returns_204_with_an_empty_body_and_revokes_the_token(
    client: TestClient, sign_in_as: SignIn
) -> None:
    headers = sign_in_as("u-underwriter")
    response = client.post("/api/v1/auth/sign-out", headers=headers)
    assert response.status_code == 204
    assert response.content == b""
    assert response.headers["x-correlation-id"]
    for path in ("/api/v1/auth/me", "/api/v1/business-date"):
        _assert_unauthenticated(client.get(path, headers=headers))
    _assert_unauthenticated(client.post("/api/v1/auth/sign-out", headers=headers))


def test_sign_out_revokes_exactly_the_presented_token(
    client: TestClient, sign_in_as: SignIn
) -> None:
    first, second = sign_in_as("u-underwriter"), sign_in_as("u-underwriter")
    other = sign_in_as("u-applicant-1")
    assert client.post("/api/v1/auth/sign-out", headers=first).status_code == 204
    assert client.get("/api/v1/auth/me", headers=second).status_code == 200
    assert client.get("/api/v1/auth/me", headers=other).status_code == 200
    assert client.post("/api/v1/auth/sign-out", headers=other).status_code == 204
    _assert_unauthenticated(client.get("/api/v1/auth/me", headers=other))


def test_signing_in_again_after_sign_out_issues_a_fresh_working_token(
    client: TestClient, sign_in_as: SignIn
) -> None:
    old = sign_in_as("u-underwriter")
    client.post("/api/v1/auth/sign-out", headers=old)
    fresh = sign_in_as("u-underwriter")
    assert fresh != old
    assert client.get("/api/v1/auth/me", headers=fresh).status_code == 200


def test_sign_out_is_a_post_route_in_the_openapi_document(client: TestClient) -> None:
    paths = client.get("/openapi.json").json()["paths"]
    assert "post" in paths["/api/v1/auth/sign-out"]


# ---- audit ------------------------------------------------------------------------------


def _signed_in_rows() -> list[Any]:
    with database.SessionLocal() as session:
        return list(
            session.execute(
                text(
                    "SELECT actor_id, actor_role, entity, entity_id, summary, changes, "
                    "correlation_id, business_date FROM audit_log WHERE action = 'SIGNED_IN'"
                )
            ).all()
        )


def test_staff_sign_in_writes_one_audit_row(client: TestClient) -> None:
    response = client.post(
        "/api/v1/auth/sign-in",
        json={"user_id": "u-policy-manager"},
        headers={"X-Correlation-ID": "cid-pm"},
    )
    token = response.json()["token"]
    rows = _signed_in_rows()
    assert len(rows) == 1
    actor_id, role, entity, entity_id, summary, changes, correlation_id, _date = rows[0]
    assert (actor_id, role, entity, entity_id) == (
        "u-policy-manager",
        "POLICY_MANAGER",
        "session",
        "u-policy-manager",
    )
    assert correlation_id == "cid-pm"
    assert "Priya Nair" in summary
    blob = f"{summary}{changes}{entity_id}"
    assert token not in blob
    assert hashlib.sha256(token.encode()).hexdigest() not in blob


def test_applicant_sign_in_and_failed_sign_in_write_no_audit_row(client: TestClient) -> None:
    client.post("/api/v1/auth/sign-in", json={"user_id": "u-applicant-1"})
    client.post("/api/v1/auth/sign-in", json={"user_id": "nobody"})
    assert _signed_in_rows() == []
    with database.SessionLocal() as session:
        assert session.execute(text("SELECT count(*) FROM session_tokens")).scalar() == 1
