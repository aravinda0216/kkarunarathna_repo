"""E10-S3 AC1-AC2 / F206-F207: EP-32 admin application listing and EP-33 override."""

from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from src.repository.database import SessionLocal
from src.types.views.application_views import ApplicationDetail
from tests.api.conftest import SignIn
from tests.conftest import LogCapture
from tests.factories.admin_api import (
    ADMIN_ID,
    OVERRIDE_COMMENT,
    OVERRIDE_REASON,
    auto_rejected,
    submit_application,
)

LIST = "/api/v1/admin/applications"
GOOD_BODY = {"reason_code": OVERRIDE_REASON, "comment": OVERRIDE_COMMENT}


@pytest.fixture
def admin(sign_in_as: SignIn) -> dict[str, str]:
    return sign_in_as(ADMIN_ID)


def _ids(client: TestClient, headers: dict[str, str], query: str = "") -> list[str]:
    response = client.get(f"{LIST}?limit=200{query}", headers=headers)
    assert response.status_code == 200, response.text
    return [item["id"] for item in response.json()["items"]]


def _override(client: TestClient, headers: dict[str, str], application_id: str, body: Any) -> Any:
    return client.post(f"{LIST}/{application_id}/override", headers=headers, json=body)


def _row_count(table: str) -> int:
    with SessionLocal() as session:
        return int(session.execute(text(f"SELECT COUNT(*) FROM {table}")).scalar_one())


def test_ac1_status_and_product_filter_returns_only_matching_items(
    client: TestClient, admin: dict[str, str]
) -> None:
    personal, vehicle = auto_rejected("PERSONAL"), auto_rejected("VEHICLE")
    approved = submit_application()

    response = client.get(f"{LIST}?status=AUTO_REJECTED&product=PERSONAL", headers=admin)

    assert response.status_code == 200
    page = response.json()
    assert [item["id"] for item in page["items"]] == [personal.id]
    assert (page["total"], page["limit"], page["offset"]) == (1, 50, 0)
    item = page["items"][0]
    assert item["state"] == "AUTO_REJECTED"
    assert item["product_code"] == "PERSONAL"
    assert item["latest_outcome"] == "AUTO_REJECT"
    assert item["policy_version"] == personal.policy_version
    assert item["amount"] == "500000.00"
    assert vehicle.id in _ids(client, admin, "&status=AUTO_REJECTED")
    assert approved.id not in _ids(client, admin, "&status=AUTO_REJECTED")
    assert vehicle.id not in _ids(client, admin, "&product=PERSONAL")


def test_ac1_status_is_repeatable(client: TestClient, admin: dict[str, str]) -> None:
    rejected, approved = auto_rejected(), submit_application()

    ids = _ids(client, admin, f"&status=AUTO_REJECTED&status={approved.state.value}")

    assert set(ids) == {rejected.id, approved.id}


def test_ac1_lists_every_application_newest_first_with_paging(
    client: TestClient, admin: dict[str, str]
) -> None:
    created = [submit_application().id, auto_rejected().id, submit_application().id]

    assert _ids(client, admin) == list(reversed(created))
    second = client.get(f"{LIST}?limit=1&offset=1", headers=admin).json()
    assert [item["id"] for item in second["items"]] == [created[1]]
    assert (second["total"], second["limit"], second["offset"]) == (3, 1, 1)


@pytest.mark.parametrize(
    "query", ["status=NOPE", "status=auto_rejected", "limit=0", "limit=201", "offset=-1"]
)
def test_ac1_unknown_status_or_bad_paging_returns_422(
    client: TestClient, admin: dict[str, str], query: str
) -> None:
    response = client.get(f"{LIST}?{query}", headers=admin)

    assert response.status_code == 422
    assert response.json()["code"] == "VALIDATION_ERROR"


def test_ac2_override_returns_200_with_state_overridden(
    client: TestClient, admin: dict[str, str]
) -> None:
    rejected = auto_rejected()
    body = {"reason_code": OVERRIDE_REASON, "comment": f"  {OVERRIDE_COMMENT}  "}

    response = _override(client, admin, rejected.id, body)

    assert response.status_code == 200, response.text
    result = response.json()
    assert set(result) == {"id", "state", "override"}
    assert (result["id"], result["state"]) == (rejected.id, "OVERRIDDEN")
    override = result["override"]
    assert override["application_id"] == rejected.id
    assert override["admin_id"] == ADMIN_ID
    assert override["original_outcome"] == "AUTO_REJECT"
    assert override["reason_code"] == OVERRIDE_REASON
    assert override["comment"] == OVERRIDE_COMMENT
    assert override["policy_version"] == rejected.policy_version
    overridden = _ids(client, admin, "&status=OVERRIDDEN")
    assert overridden == [rejected.id]


def test_ac2_override_of_a_non_auto_rejected_application_returns_409(
    client: TestClient, admin: dict[str, str]
) -> None:
    approved = submit_application()

    response = _override(client, admin, approved.id, GOOD_BODY)

    assert response.status_code == 409
    assert response.json()["code"] == "INVALID_STATE"


def test_ac2_second_override_returns_409(client: TestClient, admin: dict[str, str]) -> None:
    rejected = auto_rejected()
    assert _override(client, admin, rejected.id, GOOD_BODY).status_code == 200

    response = _override(client, admin, rejected.id, GOOD_BODY)

    assert response.status_code == 409
    assert response.json()["code"] == "INVALID_STATE"


def test_ac2_override_of_an_unknown_application_returns_404(
    client: TestClient, admin: dict[str, str]
) -> None:
    response = _override(client, admin, "APP-999999", GOOD_BODY)

    assert response.status_code == 404
    assert response.json()["code"] == "NOT_FOUND"


@pytest.mark.parametrize(
    "body",
    [
        {"reason_code": OVERRIDE_REASON},
        {"reason_code": OVERRIDE_REASON, "comment": "short"},
        {"reason_code": OVERRIDE_REASON, "comment": "    123456789    "},
        {"reason_code": OVERRIDE_REASON, "comment": "x" * 1001},
        {"reason_code": OVERRIDE_REASON, "comment": 12345678901},
        {"reason_code": "NOPE-01", "comment": OVERRIDE_COMMENT},
        {"reason_code": "", "comment": OVERRIDE_COMMENT},
        {"comment": OVERRIDE_COMMENT},
        {**GOOD_BODY, "state": "APPROVED"},
    ],
    ids=[
        "missing-comment",
        "short-comment",
        "nine-chars-after-trim",
        "comment-too-long",
        "comment-not-a-string",
        "unknown-reason-code",
        "blank-reason-code",
        "missing-reason-code",
        "extra-field",
    ],
)
def test_ac2_invalid_override_body_returns_422_and_writes_nothing(
    client: TestClient, admin: dict[str, str], body: dict[str, Any]
) -> None:
    rejected = auto_rejected()
    before = {table: _row_count(table) for table in ("overrides", "decisions", "audit_log")}

    response = _override(client, admin, rejected.id, body)

    assert response.status_code == 422, response.text
    assert response.json()["code"] == "VALIDATION_ERROR"
    assert {table: _row_count(table) for table in before} == before
    assert _ids(client, admin, "&status=AUTO_REJECTED") == [rejected.id]


def test_ac2_comment_of_exactly_ten_and_a_thousand_characters_after_trim_is_accepted(
    client: TestClient, admin: dict[str, str]
) -> None:
    short, long = auto_rejected(), auto_rejected()

    for target, comment in ((short, "  " + "a" * 10 + "  "), (long, " " + "b" * 1000 + " ")):
        response = _override(client, admin, target.id, {**GOOD_BODY, "comment": comment})
        assert response.status_code == 200, response.text
        assert response.json()["override"]["comment"] == comment.strip()


def test_ac2_override_stores_one_override_decision_and_audit_row(
    client: TestClient, admin: dict[str, str]
) -> None:
    rejected: ApplicationDetail = auto_rejected()
    before = {table: _row_count(table) for table in ("overrides", "decisions")}

    assert _override(client, admin, rejected.id, GOOD_BODY).status_code == 200

    assert _row_count("overrides") == before["overrides"] + 1
    assert _row_count("decisions") == before["decisions"] + 1
    with SessionLocal() as session:
        audit = session.execute(
            text("SELECT actor_id, entity_id FROM audit_log WHERE action='DECISION_OVERRIDDEN'")
        ).all()
    assert [tuple(row) for row in audit] == [(ADMIN_ID, rejected.id)]


def test_admin_responses_and_logs_never_carry_raw_pan_or_aadhaar(
    client: TestClient, admin: dict[str, str], logs: LogCapture
) -> None:
    rejected = auto_rejected()
    raw = ("TRLPA0002K", "800000000101")

    bodies = [
        client.get(LIST, headers=admin).text,
        _override(client, admin, rejected.id, GOOD_BODY).text,
        client.get("/api/v1/admin/audit-log", headers=admin).text,
    ]

    assert not [value for value in raw for text in [*bodies, logs.text()] if value in text]
