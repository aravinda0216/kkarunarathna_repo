"""E6-S2 AC2 / F130: EP-21 GET /api/v1/underwriting/queue (UNDERWRITER, ADMIN)."""

import pytest
from fastapi.testclient import TestClient

from src.types.enums import ApplicationState, DocumentStatus, Role
from src.types.views.application_views import ApplicationDetail
from tests.api.conftest import SignIn
from tests.factories.underwriting_api import (
    OTHER_APPLICANT,
    PERSONAL_MAX_TENURE,
    USER_BY_ROLE,
    set_document_status,
    set_state,
    submit,
)

QUEUE = "/api/v1/underwriting/queue"
QUEUE_STATES = {"MANUAL_REVIEW", "AUTO_APPROVED", "OVERRIDDEN", "DOCS_VERIFIED"}
SUMMARY_FIELDS = {
    "id",
    "applicant_id",
    "applicant_name",
    "product_code",
    "product_name",
    "amount",
    "tenure_months",
    "state",
    "policy_version",
    "latest_outcome",
    "score",
    "document_counts",
    "submitted_at",
    "updated_at",
}


@pytest.fixture
def world(client: TestClient) -> dict[str, ApplicationDetail]:
    """Applications submitted in this order, then moved to the named state."""
    names = ("verified", "pending", "review", "overridden", "rejected", "active")
    apps = {name: submit(pan=f"TRLPA{index + 30:04d}K") for index, name in enumerate(names)}
    apps["late"] = submit(OTHER_APPLICANT, pan="TRLPA0040K")
    apps["auto_rejected"] = submit(pan="TRLPA0041K", tenure_months=PERSONAL_MAX_TENURE + 1)
    for name, state in (
        ("verified", ApplicationState.DOCS_VERIFIED),
        ("pending", ApplicationState.DOCS_PENDING),
        ("review", ApplicationState.MANUAL_REVIEW),
        ("overridden", ApplicationState.OVERRIDDEN),
        ("rejected", ApplicationState.REJECTED),
        ("active", ApplicationState.ACTIVE),
    ):
        set_state(apps[name].id, state)
    return apps


def _queued(apps: dict[str, ApplicationDetail]) -> list[str]:
    return [apps[name].id for name in ("verified", "review", "overridden", "late")]


@pytest.mark.parametrize("role", [Role.UNDERWRITER, Role.ADMIN])
def test_ac2_queue_lists_queue_states_oldest_first(
    client: TestClient, sign_in_as: SignIn, world: dict[str, ApplicationDetail], role: Role
) -> None:
    response = client.get(QUEUE, headers=sign_in_as(USER_BY_ROLE[role]))
    assert response.status_code == 200, response.text
    page = response.json()
    assert [item["id"] for item in page["items"]] == _queued(world)
    assert (page["total"], page["limit"], page["offset"]) == (4, 50, 0)
    assert {item["state"] for item in page["items"]} <= QUEUE_STATES
    submitted = [item["submitted_at"] for item in page["items"]]
    assert submitted == sorted(submitted)


def test_ac2_queue_item_carries_the_summary_fields(
    client: TestClient, sign_in_as: SignIn, world: dict[str, ApplicationDetail]
) -> None:
    late = world["late"]
    set_document_status(late.documents[0].id, DocumentStatus.UPLOADED)
    set_document_status(late.documents[1].id, DocumentStatus.REJECTED)
    response = client.get(QUEUE, headers=sign_in_as(USER_BY_ROLE[Role.UNDERWRITER]))
    item = next(i for i in response.json()["items"] if i["id"] == late.id)
    assert set(item) == SUMMARY_FIELDS
    assert (item["applicant_name"], item["product_code"]) == ("Rohan Mehta", "PERSONAL")
    assert (item["amount"], item["state"]) == ("500000.00", late.state)
    assert late.score is None, "the applicant's own view hides the score"
    assert isinstance(item["score"], int)
    assert 300 <= item["score"] <= 900
    assert item["policy_version"] == late.policy_version
    total = len(late.documents)
    assert item["document_counts"] == {
        "pending": total - 2,
        "uploaded": 1,
        "verified": 0,
        "rejected": 1,
        "total": total,
    }


def test_ac2_status_filter_narrows_the_queue(
    client: TestClient, sign_in_as: SignIn, world: dict[str, ApplicationDetail]
) -> None:
    response = client.get(
        QUEUE,
        params=[("status", "OVERRIDDEN"), ("status", "DOCS_VERIFIED")],
        headers=sign_in_as(USER_BY_ROLE[Role.ADMIN]),
    )
    assert response.status_code == 200
    assert [i["id"] for i in response.json()["items"]] == [
        world["verified"].id,
        world["overridden"].id,
    ]


@pytest.mark.parametrize("status", ["DOCS_PENDING", "REJECTED", "ACTIVE", "NOT_A_STATE"])
def test_ac2_status_outside_the_queue_states_is_422(
    client: TestClient, sign_in_as: SignIn, world: dict[str, ApplicationDetail], status: str
) -> None:
    response = client.get(
        QUEUE, params={"status": status}, headers=sign_in_as(USER_BY_ROLE[Role.UNDERWRITER])
    )
    assert response.status_code == 422
    assert response.json()["code"] == "VALIDATION_ERROR"


def test_ac2_queue_is_paged(
    client: TestClient, sign_in_as: SignIn, world: dict[str, ApplicationDetail]
) -> None:
    response = client.get(
        QUEUE, params={"limit": 2, "offset": 1}, headers=sign_in_as(USER_BY_ROLE[Role.UNDERWRITER])
    )
    page = response.json()
    assert [i["id"] for i in page["items"]] == _queued(world)[1:3]
    assert (page["total"], page["limit"], page["offset"]) == (4, 2, 1)


@pytest.mark.parametrize("params", [{"limit": 0}, {"limit": 201}, {"offset": -1}])
def test_ac2_out_of_range_paging_is_422(
    client: TestClient, sign_in_as: SignIn, params: dict[str, int]
) -> None:
    response = client.get(QUEUE, params=params, headers=sign_in_as(USER_BY_ROLE[Role.ADMIN]))
    assert response.status_code == 422
    assert response.json()["code"] == "VALIDATION_ERROR"


@pytest.mark.parametrize("role", [Role.APPLICANT, Role.OPERATIONS, Role.POLICY_MANAGER])
def test_ac2_queue_is_403_for_other_roles(
    client: TestClient, sign_in_as: SignIn, world: dict[str, ApplicationDetail], role: Role
) -> None:
    response = client.get(QUEUE, headers=sign_in_as(USER_BY_ROLE[role]))
    assert response.status_code == 403
    assert response.json()["code"] == "FORBIDDEN"
    assert response.json()["details"]["required_roles"] == ["UNDERWRITER", "ADMIN"]


def test_ac2_queue_without_a_token_is_401(client: TestClient) -> None:
    response = client.get(QUEUE)
    assert response.status_code == 401
    assert response.json()["code"] == "UNAUTHENTICATED"


def test_h03_oversized_status_list_is_422(client: TestClient, sign_in_as: SignIn) -> None:
    states = [s.value for s in ApplicationState]
    response = client.get(
        QUEUE,
        params={"status": [*states, states[0]]},
        headers=sign_in_as(USER_BY_ROLE[Role.UNDERWRITER]),
    )
    assert response.status_code == 422
    assert response.json()["code"] == "VALIDATION_ERROR"
