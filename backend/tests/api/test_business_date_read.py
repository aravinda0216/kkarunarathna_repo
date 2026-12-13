"""E2-S4 AC5 / F049 + EP-06: GET /api/v1/business-date for every signed-in role."""

import re
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from src.repository import database
from src.service.clock_service import ClockService
from tests.api.conftest import SignIn

USER_IDS = [
    "u-applicant-1",
    "u-applicant-2",
    "u-policy-manager",
    "u-underwriter",
    "u-operations",
    "u-admin",
]
TIMESTAMP = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d+)?Z$")


def _get(client: TestClient, headers: dict[str, str]) -> dict[str, str | None]:
    response = client.get("/api/v1/business-date", headers=headers)
    assert response.status_code == 200, response.text
    body: dict[str, str | None] = response.json()
    return body


def test_fresh_start_shows_today_and_no_eod_for_every_role(
    client: TestClient, sign_in_as: SignIn
) -> None:
    with database.SessionLocal() as session:
        today = ClockService(session).today()
    for user_id in USER_IDS:
        assert _get(client, sign_in_as(user_id)) == {
            "business_date": today.isoformat(),
            "last_eod_business_date": None,
            "last_eod_run_at": None,
        }


def test_endpoint_reads_the_live_clock_without_caching(
    client: TestClient, sign_in_as: SignIn
) -> None:
    headers = sign_in_as("u-admin")
    start = _get(client, headers)["business_date"]
    with database.SessionLocal() as session:
        advanced = ClockService(session).advance(30)
        session.commit()
    assert advanced == datetime.fromisoformat(str(start)).date() + timedelta(days=30)
    body = _get(client, headers)
    assert body["business_date"] == advanced.isoformat()
    assert body["last_eod_business_date"] is None


def test_last_eod_run_is_reported_with_a_trailing_z(client: TestClient, sign_in_as: SignIn) -> None:
    headers = sign_in_as("u-operations")
    before = datetime.now(UTC).replace(tzinfo=None)
    with database.SessionLocal() as session:
        business_date = ClockService(session).record_eod_run()
        session.commit()
    after = datetime.now(UTC).replace(tzinfo=None)
    body = _get(client, headers)
    assert body["last_eod_business_date"] == business_date.isoformat()
    run_at = str(body["last_eod_run_at"])
    assert TIMESTAMP.match(run_at)
    parsed = datetime.fromisoformat(run_at.removesuffix("Z"))
    assert before - timedelta(seconds=2) <= parsed <= after + timedelta(seconds=2)
    for user_id in USER_IDS:
        assert _get(client, sign_in_as(user_id)) == body


@pytest.mark.parametrize("headers", [{}, {"Authorization": "Bearer nope"}])
def test_unauthenticated_callers_get_401(client: TestClient, headers: dict[str, str]) -> None:
    response = client.get("/api/v1/business-date", headers=headers)
    assert response.status_code == 401
    assert response.json()["code"] == "UNAUTHENTICATED"
    assert response.json()["details"] == {}


def test_put_is_not_allowed(client: TestClient, sign_in_as: SignIn) -> None:
    response = client.put("/api/v1/business-date", headers=sign_in_as("u-admin"), json={})
    assert response.status_code == 405
