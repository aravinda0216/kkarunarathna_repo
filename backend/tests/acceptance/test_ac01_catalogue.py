"""AC-01 / E3-S4 (F069-F073): the catalogue matches the BRD section 11.2 seed table."""

import re
from collections.abc import Callable
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from tests.factories.policy import seed_policy_dict

pytestmark = pytest.mark.ac("AC-01")

BRD = Path(__file__).resolve().parents[3] / "specs" / "brd" / "brd.md"
URL = "/api/v1/catalogue"
SignIn = Callable[[str], dict[str, str]]
SEED_VALUE_FIELDS = (
    "min_monthly_income",
    "min_age",
    "max_age",
    "min_amount",
    "max_amount",
    "min_tenure_months",
    "max_tenure_months",
    "annual_rate",
)


@pytest.fixture
def sign_in_as(client: TestClient) -> SignIn:
    def sign_in(user_id: str) -> dict[str, str]:
        response = client.post("/api/v1/auth/sign-in", json={"user_id": user_id})
        assert response.status_code == 200, response.text
        return {"Authorization": f"Bearer {response.json()['token']}"}

    return sign_in


def _brd_seed_table() -> dict[str, list[str]]:
    """Row label (lower case) -> the Personal, Vehicle, Education cells of the 11.2 seed table."""
    text = BRD.read_text(encoding="utf-8")
    anchor = re.search(r"^#+\s*11\.2\b.*$", text, re.MULTILINE)
    assert anchor, "BRD section 11.2 anchor missing"
    rows: dict[str, list[str]] = {}
    for line in text[anchor.end() :].splitlines():
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if line.lstrip().startswith("|") and len(cells) == 4 and cells[0] != "Parameter":
            rows[cells[0].lower()] = cells[1:]
        if line.startswith("| ID |"):
            break
    assert rows, "BRD seed table rows missing"
    return rows


def _row(table: dict[str, list[str]], label_fragment: str) -> list[str]:
    matches = [cells for label, cells in table.items() if label_fragment in label]
    assert len(matches) == 1, f"BRD seed table row {label_fragment!r} missing or ambiguous"
    return matches[0]


def _numbers(cell: str) -> list[str]:
    """The numbers in a BRD cell with Indian digit grouping removed: '1,00,000' -> '100000'."""
    return [match.replace(",", "") for match in re.findall(r"\d[\d,]*(?:\.\d+)?", cell)]


def _catalogue(client: TestClient, sign_in_as: SignIn) -> dict[str, Any]:
    response = client.get(URL, headers=sign_in_as("u-applicant-1"))
    assert response.status_code == 200, response.text
    body: dict[str, Any] = response.json()
    return body


def test_catalogue_lists_three_products_with_the_active_version(
    client: TestClient, sign_in_as: SignIn
) -> None:
    body = _catalogue(client, sign_in_as)

    assert body["policy_version"] == 1
    assert [p["product_code"] for p in body["products"]] == ["PERSONAL", "VEHICLE", "EDUCATION"]


def test_each_product_matches_the_seed_policy_rule_set(
    client: TestClient, sign_in_as: SignIn
) -> None:
    seed_products = {p["code"]: p for p in seed_policy_dict()["products"]}
    products = _catalogue(client, sign_in_as)["products"]

    assert len(products) == len(seed_products)
    for product in products:
        seed = seed_products[product["product_code"]]
        assert product["product_name"] == seed["name"]
        assert product["required_documents"] == seed["required_documents"]
        for field in SEED_VALUE_FIELDS:
            assert product[field] == seed[field], (product["product_code"], field)


def test_rule_sets_are_distinct_per_product(client: TestClient, sign_in_as: SignIn) -> None:
    products = _catalogue(client, sign_in_as)["products"]

    for field in ("min_monthly_income", "max_amount", "max_tenure_months", "annual_rate"):
        assert len({product[field] for product in products}) == len(products), field


def test_response_matches_the_brd_seed_table(client: TestClient, sign_in_as: SignIn) -> None:
    table = _brd_seed_table()
    products = _catalogue(client, sign_in_as)["products"]
    income, ages, amounts = (_row(table, k) for k in ("min monthly income", "age range", "amount"))
    tenures, rates = _row(table, "tenure"), _row(table, "interest rate")

    assert len(products) == len(income)
    for index, product in enumerate(products):
        code = product["product_code"]
        assert [Decimal(n) for n in _numbers(income[index])] == [
            Decimal(product["min_monthly_income"])
        ], code
        assert _numbers(ages[index]) == [str(product["min_age"]), str(product["max_age"])], code
        assert [Decimal(n) for n in _numbers(amounts[index])] == [
            Decimal(product["min_amount"]),
            Decimal(product["max_amount"]),
        ], code
        assert _numbers(tenures[index]) == [
            str(product["min_tenure_months"]),
            str(product["max_tenure_months"]),
        ], code
        assert [Decimal(n) for n in _numbers(rates[index])] == [Decimal(product["annual_rate"])]


def test_unauthenticated_request_is_rejected(client: TestClient) -> None:
    assert client.get(URL).status_code == 401
