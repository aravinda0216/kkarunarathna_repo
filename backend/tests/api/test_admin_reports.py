"""E10-S3 AC3-AC4 / F208-F209: EP-34 portfolio and EP-35 audit log."""

import re
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

from tests.api.conftest import SignIn
from tests.factories.admin_api import (
    ADMIN_ID,
    OVERRIDE_COMMENT,
    OVERRIDE_REASON,
    active_loans,
    audit_rows,
    auto_rejected,
)

PORTFOLIO = "/api/v1/admin/portfolio"
AUDIT = "/api/v1/admin/audit-log"
MONEY = re.compile(r"^-?\d+\.\d{2}$")
BUCKETS = ["CURRENT", "DPD_30", "DPD_60", "DPD_90", "NPA"]


@pytest.fixture
def admin(sign_in_as: SignIn) -> dict[str, str]:
    return sign_in_as(ADMIN_ID)


def test_ac3_portfolio_returns_product_and_bucket_aggregates_with_string_money(
    client: TestClient, admin: dict[str, str]
) -> None:
    active_loans()

    response = client.get(PORTFOLIO, headers=admin)

    assert response.status_code == 200, response.text
    view = response.json()
    business_date = client.get("/api/v1/business-date", headers=admin).json()["business_date"]
    assert view["business_date"] == business_date
    assert view["active_loan_count"] == 3
    assert view["total_outstanding_principal"] == "1250000.75"
    assert isinstance(view["total_overdue"], str)
    assert MONEY.match(view["total_overdue"])
    assert view["by_product"] == [
        {
            "product_code": "PERSONAL",
            "product_name": "Personal Loan",
            "loan_count": 2,
            "outstanding_principal": "450000.50",
        },
        {
            "product_code": "VEHICLE",
            "product_name": "Vehicle Loan",
            "loan_count": 1,
            "outstanding_principal": "800000.25",
        },
    ]
    assert [row["bucket"] for row in view["by_bucket"]] == BUCKETS
    assert [row["outstanding_principal"] for row in view["by_bucket"]] == [
        "300000.00",
        "150000.50",
        "0.00",
        "0.00",
        "800000.25",
    ]
    assert [row["loan_count"] for row in view["by_bucket"]] == [1, 1, 0, 0, 1]


def test_ac3_empty_portfolio_has_every_bucket_and_zero_money_strings(
    client: TestClient, admin: dict[str, str]
) -> None:
    view = client.get(PORTFOLIO, headers=admin).json()

    assert (view["active_loan_count"], view["by_product"]) == (0, [])
    assert view["total_outstanding_principal"] == view["total_overdue"] == "0.00"
    assert [(row["bucket"], row["outstanding_principal"]) for row in view["by_bucket"]] == [
        (bucket, "0.00") for bucket in BUCKETS
    ]
    assert sum(Decimal(row["outstanding_principal"]) for row in view["by_bucket"]) == 0


def test_ac4_audit_log_filters_by_action_newest_first(
    client: TestClient, admin: dict[str, str]
) -> None:
    first, second = auto_rejected(), auto_rejected()
    for target in (first, second):
        body = {"reason_code": OVERRIDE_REASON, "comment": OVERRIDE_COMMENT}
        response = client.post(
            f"/api/v1/admin/applications/{target.id}/override", headers=admin, json=body
        )
        assert response.status_code == 200, response.text
    audit_rows(2)

    response = client.get(f"{AUDIT}?action=DECISION_OVERRIDDEN", headers=admin)

    assert response.status_code == 200
    page = response.json()
    assert (page["total"], page["limit"], page["offset"]) == (2, 50, 0)
    assert [entry["entity_id"] for entry in page["items"]] == [second.id, first.id]
    entry = page["items"][0]
    assert entry["action"] == "DECISION_OVERRIDDEN"
    assert entry["actor_id"] == ADMIN_ID
    assert entry["actor_role"] == "ADMIN"
    assert entry["actor_name"]
    assert entry["changes"]["reason_code"] == OVERRIDE_REASON
    assert entry["changes"]["original_decision"] == "AUTO_REJECT"
    assert entry["policy_version"] == second.policy_version


def test_ac4_audit_log_pages_do_not_overlap_and_total_ignores_the_window(
    client: TestClient, admin: dict[str, str]
) -> None:
    audit_rows(5)
    everything = client.get(f"{AUDIT}?limit=200", headers=admin).json()

    pages = [client.get(f"{AUDIT}?limit=2&offset={n}", headers=admin).json() for n in (0, 2)]

    assert everything["total"] >= 5
    stamps = [entry["created_at"] for entry in everything["items"]]
    assert stamps == sorted(stamps, reverse=True)
    assert [entry["id"] for page in pages for entry in page["items"]] == [
        entry["id"] for entry in everything["items"][:4]
    ]
    assert {page["total"] for page in pages} == {everything["total"]}
    assert [(page["limit"], page["offset"]) for page in pages] == [(2, 0), (2, 2)]


def test_ac4_audit_log_filters_by_entity_actor_and_business_dates(
    client: TestClient, admin: dict[str, str]
) -> None:
    audit_rows(3)
    today = client.get("/api/v1/business-date", headers=admin).json()["business_date"]

    query = f"entity=document&actor_id=u-underwriter&from_date={today}&to_date={today}"
    page = client.get(f"{AUDIT}?{query}", headers=admin).json()
    before = client.get(f"{AUDIT}?to_date=2000-01-01", headers=admin).json()

    assert page["total"] == 3
    assert {(e["entity"], e["actor_id"], e["business_date"]) for e in page["items"]} == {
        ("document", "u-underwriter", today)
    }
    assert (before["total"], before["items"]) == (0, [])


@pytest.mark.parametrize(
    "query",
    [
        "action=NOT_AN_ACTION",
        "action=decision_overridden",
        "from_date=2026-13-01",
        "to_date=yesterday",
        "limit=0",
        "offset=-1",
    ],
)
def test_ac4_unknown_action_or_bad_date_returns_422(
    client: TestClient, admin: dict[str, str], query: str
) -> None:
    response = client.get(f"{AUDIT}?{query}", headers=admin)

    assert response.status_code == 422
    assert response.json()["code"] == "VALIDATION_ERROR"


def test_ac4_audit_log_filters_by_entity_id(client: TestClient, admin: dict[str, str]) -> None:
    audit_rows(3)

    page = client.get(f"{AUDIT}?entity=document&entity_id=DOC-000002", headers=admin).json()
    unknown = client.get(f"{AUDIT}?entity_id=DOC-999999", headers=admin).json()

    assert page["total"] == 1
    assert [(e["entity"], e["entity_id"]) for e in page["items"]] == [("document", "DOC-000002")]
    assert (unknown["total"], unknown["items"]) == (0, [])
