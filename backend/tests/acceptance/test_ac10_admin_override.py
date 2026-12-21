"""AC-10 (E10-S3 AC2, BR-14): an admin overrides an AUTO_REJECT and the case reaches underwriting.

Journey through the real HTTP routes: the admin finds the AUTO_REJECTED application, overrides
it with a reason code from the pinned policy, the application is OVERRIDDEN and sits in the
underwriter queue, a Decision OVERRIDE is stored and the DECISION_OVERRIDDEN audit entry keeps
the original decision, the reason code and the policy version.
"""

from typing import Any

import pytest
from fastapi.testclient import TestClient

from src.repository.database import SessionLocal
from src.service.application_query_service import ApplicationQueryService
from src.service.underwriting_service import UnderwritingService
from src.types.enums import ApplicationState, DecisionOutcome
from tests.factories.admin_api import ADMIN_ID, OVERRIDE_COMMENT, OVERRIDE_REASON, auto_rejected
from tests.factories.intake import ADMIN, UNDERWRITER

pytestmark = pytest.mark.ac("AC-10")

ADMIN_API = "/api/v1/admin"


def _sign_in(client: TestClient, user_id: str) -> dict[str, str]:
    response = client.post("/api/v1/auth/sign-in", json={"user_id": user_id})
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['token']}"}


def _overridden_audit_entry(client: TestClient, headers: dict[str, str]) -> dict[str, Any]:
    response = client.get(f"{ADMIN_API}/audit-log?action=DECISION_OVERRIDDEN", headers=headers)
    assert response.status_code == 200, response.text
    page = response.json()
    assert page["total"] == 1
    entry: dict[str, Any] = page["items"][0]
    return entry


def test_ac10_admin_override_sends_an_auto_rejected_application_to_underwriting(
    client: TestClient,
) -> None:
    admin = _sign_in(client, ADMIN_ID)
    rejected = auto_rejected()
    listed = client.get(f"{ADMIN_API}/applications?status=AUTO_REJECTED", headers=admin).json()
    assert [item["id"] for item in listed["items"]] == [rejected.id]

    response = client.post(
        f"{ADMIN_API}/applications/{rejected.id}/override",
        headers=admin,
        json={"reason_code": OVERRIDE_REASON, "comment": OVERRIDE_COMMENT},
    )

    assert response.status_code == 200, response.text
    assert response.json()["state"] == "OVERRIDDEN"
    with SessionLocal() as session:
        queue = UnderwritingService(session).queue(UNDERWRITER)
        detail = ApplicationQueryService(session).get(rejected.id, ADMIN)
    assert [(item.id, item.state) for item in queue.items] == [
        (rejected.id, ApplicationState.OVERRIDDEN)
    ]
    assert [decision.outcome for decision in detail.decisions] == [
        DecisionOutcome.AUTO_REJECT,
        DecisionOutcome.OVERRIDE,
    ]
    override_decision = detail.decisions[-1]
    assert override_decision.decided_by == ADMIN_ID
    assert [reason.code for reason in override_decision.reason_codes] == [OVERRIDE_REASON]
    assert override_decision.policy_version == rejected.policy_version
    entry = _overridden_audit_entry(client, admin)
    assert (entry["entity_id"], entry["actor_id"]) == (rejected.id, ADMIN_ID)
    assert entry["policy_version"] == rejected.policy_version
    assert entry["changes"]["original_decision"] == "AUTO_REJECT"
    assert entry["changes"]["original_decision_id"] == rejected.decision.id
    assert entry["changes"]["reason_code"] == OVERRIDE_REASON
    assert entry["changes"]["policy_version"] == rejected.policy_version
