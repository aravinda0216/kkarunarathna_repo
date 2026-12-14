"""E2-S4 AC1-AC3 / F044-F047 + EP-04: users, sign-in, sign-out and /me over HTTP."""

import hashlib
import re
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from src.repository import database
from tests.api.conftest import SignIn
from tests.conftest import LogCapture

USERS = [
    {"id": "u-applicant-1", "display_name": "Asha Verma", "role": "APPLICANT"},
    {"id": "u-applicant-2", "display_name": "Rohan Mehta", "role": "APPLICANT"},
    {"id": "u-policy-manager", "display_name": "Priya Nair", "role": "POLICY_MANAGER"},
    {"id": "u-underwriter", "display_name": "Vikram Rao", "role": "UNDERWRITER"},
    {"id": "u-operations", "display_name": "Meera Iyer", "role": "OPERATIONS"},
    {"id": "u-admin", "display_name": "Arjun Kapoor", "role": "ADMIN"},
]
ENVELOPE = {"code", "message", "details"}
PAN, AADHAAR = "ABCDE1234F", "123456789012"


def _token(headers: dict[str, str]) -> str:
    return headers["Authorization"].removeprefix("Bearer ")


def _assert_unauthenticated(response: Any) -> None:
    assert response.status_code == 401
    body = response.json()
    assert set(body) == ENVELOPE
    assert body["code"] == "UNAUTHENTICATED"
    assert body["message"]
    assert body["details"] == {}
    assert response.headers["x-correlation-id"]


# ---- EP-02 GET /auth/users -------------------------------------------------------------


def test_users_lists_the_six_seeded_users_in_order(client: TestClient) -> None:
    response = client.get("/api/v1/auth/users")
    assert response.status_code == 200
    assert response.json() == {"items": USERS, "total": 6, "limit": 50, "offset": 0}


def test_users_never_exposes_profiles_or_pii(client: TestClient) -> None:
    body = client.get("/api/v1/auth/users").text
    assert not re.search(r"pan|aadhaar|profile|token", body, re.IGNORECASE)


def test_users_is_public_even_with_a_bad_token(client: TestClient) -> None:
    headers = {"Authorization": "Bearer nonsense"}
    assert client.get("/api/v1/auth/users", headers=headers).status_code == 200


@pytest.mark.parametrize(
    ("query", "expected"),
    [
        ("limit=2&offset=1", USERS[1:3]),
        ("limit=6&offset=4", USERS[4:6]),
        ("limit=200", USERS),
        ("limit=1&offset=5", USERS[5:6]),
        ("limit=3&offset=6", []),
        ("offset=99", []),
    ],
)
def test_users_paging_windows(client: TestClient, query: str, expected: list[Any]) -> None:
    body = client.get(f"/api/v1/auth/users?{query}").json()
    assert body["items"] == expected
    assert body["total"] == 6


@pytest.mark.parametrize(
    "query",
    ["limit=0", "limit=201", "offset=-1", "limit=abc", "offset=1.5", f"limit=1&offset=x&pan={PAN}"],
)
def test_users_rejects_bad_paging_without_echo(client: TestClient, query: str) -> None:
    response = client.get(f"/api/v1/auth/users?{query}")
    assert response.status_code == 422
    body = response.json()
    assert body["code"] == "VALIDATION_ERROR"
    errors = body["details"]["errors"]
    assert errors
    assert all(set(error) == {"field", "message"} for error in errors)
    assert "abc" not in str(body["details"])
    assert PAN not in response.text


def test_users_rejects_post(client: TestClient) -> None:
    assert client.post("/api/v1/auth/users", json={}).status_code == 405


# ---- EP-03 POST /auth/sign-in ----------------------------------------------------------


@pytest.mark.parametrize("user", USERS, ids=[u["id"] for u in USERS])
def test_sign_in_returns_token_and_user(client: TestClient, user: dict[str, str]) -> None:
    response = client.post("/api/v1/auth/sign-in", json={"user_id": user["id"]})
    assert response.status_code == 200
    body = response.json()
    assert set(body) == {"token", "token_type", "user"}
    assert body["token_type"] == "Bearer"
    assert body["user"] == user
    assert re.fullmatch(r"[A-Za-z0-9_-]{43}", body["token"])
    me = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {body['token']}"})
    assert me.status_code == 200
    assert (me.json()["id"], me.json()["role"]) == (user["id"], user["role"])


def test_sign_in_issues_distinct_tokens_that_all_stay_valid(
    client: TestClient, sign_in_as: SignIn
) -> None:
    first, second = sign_in_as("u-underwriter"), sign_in_as("u-underwriter")
    assert first != second
    assert client.get("/api/v1/auth/me", headers=first).status_code == 200
    assert client.get("/api/v1/auth/me", headers=second).status_code == 200


def test_sign_in_stores_only_the_token_hash(client: TestClient, sign_in_as: SignIn) -> None:
    token = _token(sign_in_as("u-admin"))
    with database.SessionLocal() as session:
        hashes = [r[0] for r in session.execute(text("SELECT token_hash FROM session_tokens"))]
    assert hashes == [hashlib.sha256(token.encode()).hexdigest()]


@pytest.mark.parametrize("user_id", ["9999", "U-ADMIN", "u-admin ", "u-nobody", "x" * 5000, PAN])
def test_sign_in_unknown_user_is_404_without_echo(client: TestClient, user_id: str) -> None:
    response = client.post("/api/v1/auth/sign-in", json={"user_id": user_id})
    assert response.status_code == 404
    body = response.json()
    assert set(body) == ENVELOPE
    assert body["code"] == "NOT_FOUND"
    assert user_id not in body["message"]
    assert "token" not in body


@pytest.mark.parametrize(
    "body",
    [{}, {"user_id": ""}, {"user_id": None}, {"user_id": 9999}, ["u-admin"], "u-admin", ""],
)
def test_sign_in_validates_the_body(client: TestClient, body: Any) -> None:
    response = client.post("/api/v1/auth/sign-in", json=body)
    assert response.status_code == 422
    assert response.json()["code"] == "VALIDATION_ERROR"
    assert response.json()["details"]["errors"]


def test_sign_in_missing_field_names_user_id(client: TestClient) -> None:
    errors = client.post("/api/v1/auth/sign-in", json={}).json()["details"]["errors"]
    assert [e["field"] for e in errors] == ["user_id"]


def test_sign_in_rejects_extra_properties_instead_of_escalating(client: TestClient) -> None:
    response = client.post(
        "/api/v1/auth/sign-in", json={"user_id": "u-applicant-1", "role": "ADMIN"}
    )
    assert response.status_code == 422


def test_sign_in_broken_json_is_422_without_echo(client: TestClient) -> None:
    response = client.post(
        "/api/v1/auth/sign-in",
        content='{"user_id": ABCDE1234F',
        headers={"Content-Type": "application/json"},
    )
    assert response.status_code == 422
    assert "ABCDE" not in response.text


def test_sign_in_rejects_get(client: TestClient) -> None:
    assert client.get("/api/v1/auth/sign-in").status_code == 405


def test_sign_in_never_logs_the_token(client: TestClient, logs: LogCapture) -> None:
    token = client.post("/api/v1/auth/sign-in", json={"user_id": "u-admin"}).json()["token"]
    client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert token not in logs.text()
    assert hashlib.sha256(token.encode()).hexdigest() not in logs.text()


# ---- EP-05 GET /auth/me ----------------------------------------------------------------


@pytest.mark.parametrize("user", USERS, ids=[u["id"] for u in USERS])
def test_me_returns_identity_and_profile_only_for_applicants(
    client: TestClient, sign_in_as: SignIn, user: dict[str, str]
) -> None:
    response = client.get("/api/v1/auth/me", headers=sign_in_as(user["id"]))
    assert response.status_code == 200
    body = response.json()
    assert set(body) == {"id", "display_name", "role", "profile"}
    assert {k: body[k] for k in ("id", "display_name", "role")} == user
    if user["role"] != "APPLICANT":
        assert body["profile"] is None


def test_me_masks_the_applicant_profile(client: TestClient, sign_in_as: SignIn) -> None:
    body = client.get("/api/v1/auth/me", headers=sign_in_as("u-applicant-1")).json()
    assert body["profile"] == {
        "full_name": "Asha Verma",
        "date_of_birth": "1991-04-12",
        "declared_monthly_income": "85000.00",
        "pan_masked": "XXXXX0000X",
        "aadhaar_masked": "XXXX XXXX 0000",
    }
    second = client.get("/api/v1/auth/me", headers=sign_in_as("u-applicant-2")).json()
    assert second["profile"]["pan_masked"] == "XXXXX0001X"
    assert second["profile"]["aadhaar_masked"] == "XXXX XXXX 0001"


def test_me_never_returns_raw_pan_or_aadhaar(client: TestClient, sign_in_as: SignIn) -> None:
    with database.SessionLocal() as session:
        rows = session.execute(text("SELECT pan, aadhaar FROM applicant_profiles")).all()
    text_body = client.get("/api/v1/auth/me", headers=sign_in_as("u-applicant-1")).text
    for pan, aadhaar in rows:
        assert pan not in text_body
        assert aadhaar not in text_body


def test_me_for_an_applicant_without_a_profile_row_has_null_profile(
    client: TestClient, sign_in_as: SignIn
) -> None:
    headers = sign_in_as("u-applicant-2")
    with database.SessionLocal() as session:
        session.execute(text("DELETE FROM applicant_profiles WHERE user_id = 'u-applicant-2'"))
        session.commit()
    assert client.get("/api/v1/auth/me", headers=headers).json()["profile"] is None


def _bad_headers(good: str) -> list[dict[str, str]]:
    flipped = good[:-1] + ("A" if good[-1] != "A" else "B")
    return [
        {},
        {"Authorization": "Bearer"},
        {"Authorization": "Bearer "},
        {"Authorization": "Bearer bogus"},
        {"Authorization": "Basic dXNlcjpwdw=="},
        {"Authorization": good},
        {"Authorization": f"Token {good}"},
        {"Authorization": f"Bearer {flipped}"},
        {"Authorization": f"Bearer {good[:20]}"},
        {"Authorization": "Bearer " + "A" * 10000},
        {"Authorization": f"Bearer {PAN}"},
        {"Authorization": "Bearer u-admin"},
        {"Authorization": f"Bearer {good} extra"},
    ]


@pytest.mark.parametrize("path", ["/api/v1/auth/me", "/api/v1/business-date"])
def test_invalid_credentials_are_401(client: TestClient, sign_in_as: SignIn, path: str) -> None:
    good = _token(sign_in_as("u-operations"))
    for headers in _bad_headers(good):
        _assert_unauthenticated(client.get(path, headers=headers))


def test_bearer_scheme_is_case_insensitive(client: TestClient, sign_in_as: SignIn) -> None:
    token = _token(sign_in_as("u-admin"))
    assert (
        client.get("/api/v1/auth/me", headers={"Authorization": f"bearer {token}"}).status_code
        == 200
    )
    assert (
        client.get("/api/v1/auth/me", headers={"Authorization": f"BEARER {token}"}).status_code
        == 200
    )


def test_401_echoes_the_correlation_id_and_challenges(client: TestClient) -> None:
    response = client.get("/api/v1/auth/me", headers={"X-Correlation-ID": "probe-401-1"})
    assert response.status_code == 401
    assert response.headers["x-correlation-id"] == "probe-401-1"
    assert response.headers["www-authenticate"] == "Bearer"


def test_me_rejects_post(client: TestClient, sign_in_as: SignIn) -> None:
    assert client.post("/api/v1/auth/me", headers=sign_in_as("u-admin"), json={}).status_code == 405


def test_revoked_token_is_401_but_the_users_other_token_lives(
    client: TestClient, sign_in_as: SignIn
) -> None:
    first, second = sign_in_as("u-admin"), sign_in_as("u-admin")
    with database.SessionLocal() as session:
        session.execute(
            text("UPDATE session_tokens SET revoked_at = CURRENT_TIMESTAMP WHERE token_hash = :h"),
            {"h": hashlib.sha256(_token(first).encode()).hexdigest()},
        )
        session.commit()
    _assert_unauthenticated(client.get("/api/v1/auth/me", headers=first))
    assert client.get("/api/v1/auth/me", headers=second).status_code == 200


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


def test_every_group_e_route_is_listed_with_its_path_and_method(app: Any) -> None:
    routes = {
        (method, route.path)
        for route in app.routes
        if hasattr(route, "methods")
        for method in route.methods
        if route.path.startswith("/api/")
    }
    assert routes == {
        ("GET", "/api/v1/auth/users"),
        ("POST", "/api/v1/auth/sign-in"),
        ("POST", "/api/v1/auth/sign-out"),
        ("GET", "/api/v1/auth/me"),
        ("GET", "/api/v1/business-date"),
        # Group F: EP-09 catalogue (E3-S4); EP-10..EP-14 and EP-36 policy editor (E4-S1)
        ("GET", "/api/v1/catalogue"),
        ("GET", "/api/v1/policies"),
        ("GET", "/api/v1/policies/active"),
        ("GET", "/api/v1/policies/editor-metadata"),
        ("GET", "/api/v1/policies/{version}"),
        ("POST", "/api/v1/policies/validate"),
        ("POST", "/api/v1/policies"),
        # Group G: EP-07, EP-08 (E8-S4); EP-15..EP-17 (E5-S5); EP-18..EP-23 (E6-S2);
        # EP-29..EP-31 (E8-S4); EP-32..EP-35 (E10-S3)
        ("POST", "/api/v1/business-date/advance"),
        ("POST", "/api/v1/operations/eod"),
        ("POST", "/api/v1/applications"),
        ("GET", "/api/v1/applications"),
        ("GET", "/api/v1/applications/{application_id}"),
        ("POST", "/api/v1/applications/{application_id}/documents/{document_id}/upload"),
        ("POST", "/api/v1/applications/{application_id}/documents/{document_id}/verify"),
        ("POST", "/api/v1/applications/{application_id}/documents/{document_id}/reject"),
        ("GET", "/api/v1/underwriting/queue"),
        ("POST", "/api/v1/applications/{application_id}/request-reupload"),
        ("POST", "/api/v1/applications/{application_id}/reject"),
        ("POST", "/api/v1/loans/{loan_id}/repayments"),
        ("GET", "/api/v1/disbursements/pending"),
        ("POST", "/api/v1/loans/{loan_id}/disburse"),
        ("GET", "/api/v1/admin/applications"),
        ("POST", "/api/v1/admin/applications/{application_id}/override"),
        ("GET", "/api/v1/admin/portfolio"),
        ("GET", "/api/v1/admin/audit-log"),
    }
