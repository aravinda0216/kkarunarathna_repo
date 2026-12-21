"""EP-16 and EP-17 (E5-S5 AC4): ownership, staff visibility, filters, paging and 404s."""

import pytest
from fastapi.testclient import TestClient

from tests.api.conftest import SignIn
from tests.factories.applications_api import APPLICANT_1, APPLICANT_2, APPLICATIONS, submit

STAFF = ["u-underwriter", "u-admin"]


def _ids(client: TestClient, headers: dict[str, str], query: str = "") -> list[str]:
    response = client.get(f"{APPLICATIONS}?limit=200{query}", headers=headers)
    assert response.status_code == 200
    return [item["id"] for item in response.json()["items"]]


def test_ac4_applicant_lists_only_their_own_applications(
    client: TestClient, sign_in_as: SignIn
) -> None:
    first, second = sign_in_as(APPLICANT_1), sign_in_as(APPLICANT_2)
    mine = submit(client, first)["id"]
    theirs = submit(client, second, pan="TRLPA0003K", aadhaar="800000000102")["id"]
    page = client.get(APPLICATIONS, headers=first, params={"limit": 200}).json()
    assert all(item["applicant_id"] == APPLICANT_1 for item in page["items"])
    assert mine in _ids(client, first)
    assert theirs not in _ids(client, first)
    assert theirs in _ids(client, second)
    assert mine not in _ids(client, second)
    assert page["total"] == len(page["items"])


@pytest.mark.parametrize("staff", STAFF)
def test_ac4_staff_list_every_application_newest_first(
    client: TestClient, sign_in_as: SignIn, staff: str
) -> None:
    mine = submit(client, sign_in_as(APPLICANT_1))["id"]
    theirs = submit(client, sign_in_as(APPLICANT_2), pan="TRLPA0003K")["id"]
    page = client.get(APPLICATIONS, headers=sign_in_as(staff), params={"limit": 200}).json()
    assert {mine, theirs} <= {item["id"] for item in page["items"]}
    submitted = [item["submitted_at"] for item in page["items"]]
    assert submitted == sorted(submitted, reverse=True)
    assert any(item["score"] is not None for item in page["items"])


def test_ac4_list_filters_by_status_and_product_and_pages(
    client: TestClient, sign_in_as: SignIn
) -> None:
    created = submit(client, sign_in_as(APPLICANT_1))
    staff = sign_in_as("u-underwriter")
    assert created["id"] in _ids(client, staff, f"&status={created['state']}&status=REJECTED")
    assert created["id"] not in _ids(client, staff, "&status=CLOSED")
    assert created["id"] in _ids(client, staff, "&product=PERSONAL")
    assert created["id"] not in _ids(client, staff, "&product=VEHICLE")
    newer = submit(client, sign_in_as(APPLICANT_2), pan="TRLPA0003K")["id"]
    page = client.get(APPLICATIONS, headers=staff, params={"limit": 1, "offset": 1}).json()
    assert (page["limit"], page["offset"], page["total"]) == (1, 1, 2)
    assert [item["id"] for item in page["items"]] == [created["id"]] != [newer]


@pytest.mark.parametrize(
    "query", ["status=BOGUS", "limit=0", "limit=201", "offset=-1", "limit=abc"]
)
def test_ac4_bad_list_query_is_validation_error(
    client: TestClient, sign_in_as: SignIn, query: str
) -> None:
    response = client.get(f"{APPLICATIONS}?{query}", headers=sign_in_as("u-underwriter"))
    assert response.status_code == 422
    assert response.json()["code"] == "VALIDATION_ERROR"


def test_ac4_another_applicants_application_is_not_found(
    client: TestClient, sign_in_as: SignIn
) -> None:
    first, second = sign_in_as(APPLICANT_1), sign_in_as(APPLICANT_2)
    mine = submit(client, first)["id"]
    response = client.get(f"{APPLICATIONS}/{mine}", headers=second)
    assert response.status_code == 404
    assert response.json()["code"] == "NOT_FOUND"
    own = client.get(f"{APPLICATIONS}/{mine}", headers=first)
    assert own.status_code == 200
    assert (own.json()["score"], own.json()["bureau_flags"]) == (None, None)


@pytest.mark.parametrize("staff", STAFF)
def test_ac4_staff_read_any_application_with_score_and_flags(
    client: TestClient, sign_in_as: SignIn, staff: str
) -> None:
    created = submit(client, sign_in_as(APPLICANT_1))["id"]
    response = client.get(f"{APPLICATIONS}/{created}", headers=sign_in_as(staff))
    assert response.status_code == 200
    body = response.json()
    assert isinstance(body["score"], int)
    assert isinstance(body["bureau_flags"], dict)


def test_ac4_unknown_application_is_not_found(client: TestClient, sign_in_as: SignIn) -> None:
    response = client.get(f"{APPLICATIONS}/APP-999999", headers=sign_in_as("u-underwriter"))
    assert response.status_code == 404
    assert response.json()["code"] == "NOT_FOUND"
