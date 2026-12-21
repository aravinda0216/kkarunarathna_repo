"""VULN-H01..H03: EP-25 list parameters are bounded and validated, scoped at the data layer."""

from typing import Any

import pytest
from fastapi.testclient import TestClient

from src.types.enums import Bucket, LoanState
from tests.api.conftest import SignIn
from tests.factories.operations_api import OPERATOR_ID, OTHER_APPLICANT_ID, OWNER_ID, create_loan

LOANS = "/api/v1/loans"


@pytest.fixture
def ops(sign_in_as: SignIn) -> dict[str, str]:
    return sign_in_as(OPERATOR_ID)


@pytest.fixture
def owner(sign_in_as: SignIn) -> dict[str, str]:
    return sign_in_as(OWNER_ID)


@pytest.mark.parametrize("param", ["q", "product"])
def test_h01_over_long_text_filters_are_422(
    client: TestClient, ops: dict[str, str], param: str
) -> None:
    assert client.get(LOANS, params={param: "a" * 64}, headers=ops).status_code == 200
    response = client.get(LOANS, params={param: "a" * 65}, headers=ops)
    assert response.status_code == 422
    assert response.json()["code"] == "VALIDATION_ERROR"


def test_h01_q_wildcards_and_quotes_match_literally(
    client: TestClient, ops: dict[str, str]
) -> None:
    create_loan("ACTIVE")
    for needle in ("%", "_", "' OR 1=1 --"):
        assert client.get(LOANS, params={"q": needle}, headers=ops).json()["total"] == 0


def test_h01_blank_q_matches_everything(client: TestClient, ops: dict[str, str]) -> None:
    create_loan("ACTIVE")
    assert client.get(LOANS, params={"q": "  "}, headers=ops).json()["total"] == 1


def test_h02_applicant_list_and_total_never_include_other_applicants(
    client: TestClient, owner: dict[str, str]
) -> None:
    mine = create_loan("ACTIVE")
    theirs = create_loan("ACTIVE", applicant_id=OTHER_APPLICANT_ID)
    body = client.get(LOANS, params={"q": theirs}, headers=owner).json()
    assert (body["items"], body["total"]) == ([], 0)
    body = client.get(LOANS, headers=owner).json()
    assert ([i["id"] for i in body["items"]], body["total"]) == ([mine], 1)
    assert client.get(f"{LOANS}/{theirs}", headers=owner).status_code == 404
    assert client.get(f"{LOANS}/{theirs}/schedule", headers=owner).status_code == 404


@pytest.mark.parametrize(
    "params",
    [
        {"status": "NOT_A_STATE"},
        {"bucket": "DPD_999"},
        {"status": ["ACTIVE"] * 4 + ["CLOSED"] * 4},
        {"bucket": ["CURRENT"] * 6},
    ],
)
def test_h03_invalid_or_oversized_status_and_bucket_lists_are_422(
    client: TestClient, ops: dict[str, str], params: dict[str, Any]
) -> None:
    response = client.get(LOANS, params=params, headers=ops)
    assert response.status_code == 422
    assert response.json()["code"] == "VALIDATION_ERROR"


def test_h03_every_member_of_each_enum_is_accepted_together(
    client: TestClient, ops: dict[str, str]
) -> None:
    params = {"status": [s.value for s in LoanState], "bucket": [b.value for b in Bucket]}
    assert client.get(LOANS, params=params, headers=ops).status_code == 200
