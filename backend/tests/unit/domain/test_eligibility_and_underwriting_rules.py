"""E5-S3 AC1-AC4: income check, hard rules, decision bands, checklist (F103-F108)."""

import json
from decimal import Decimal
from pathlib import Path

import pytest
from pydantic import ValidationError

from src.domain.eligibility_rules import check_income, checklist, hard_rules
from src.domain.underwriting_rules import decide
from src.types.enums import DecisionOutcome
from src.types.policy_document import PolicyDocument, Product
from src.types.underwriting import DecisionResult

FIXTURE = Path(__file__).parents[2] / "fixtures" / "policy_v1.json"
CENT = Decimal("0.01")


@pytest.fixture(scope="module")
def products() -> dict[str, Product]:
    doc = PolicyDocument.model_validate(json.loads(FIXTURE.read_text(encoding="utf-8")))
    return {p.code: p for p in doc.products}


@pytest.fixture
def personal(products: dict[str, Product]) -> Product:
    return products["PERSONAL"]


def test_income_below_minimum_fails(personal: Product) -> None:
    assert check_income(personal, Decimal("24999.99")) == ["R-INC-01"]


def test_income_at_minimum_passes(personal: Product) -> None:
    assert check_income(personal, Decimal("25000.00")) == []


def test_income_boundary_for_every_product(products: dict[str, Product]) -> None:
    for product in products.values():
        assert check_income(product, product.min_monthly_income - CENT) == ["R-INC-01"]
        assert check_income(product, product.min_monthly_income) == []


@pytest.mark.parametrize(
    ("age", "expected"), [(21, []), (58, []), (20, ["R-AGE-01"]), (59, ["R-AGE-01"])]
)
def test_age_inclusive_range(personal: Product, age: int, expected: list[str]) -> None:
    assert hard_rules(personal, age, Decimal("100000.00"), 24) == expected


def test_amount_range_inclusive(personal: Product) -> None:
    assert hard_rules(personal, 30, personal.min_amount, 24) == []
    assert hard_rules(personal, 30, personal.max_amount, 24) == []
    assert hard_rules(personal, 30, personal.min_amount - CENT, 24) == ["R-AMT-01"]
    assert hard_rules(personal, 30, personal.max_amount + CENT, 24) == ["R-AMT-01"]


def test_tenure_range_inclusive(personal: Product) -> None:
    amount = Decimal("100000.00")
    assert hard_rules(personal, 30, amount, personal.min_tenure_months) == []
    assert hard_rules(personal, 30, amount, personal.max_tenure_months) == []
    assert hard_rules(personal, 30, amount, personal.min_tenure_months - 1) == ["R-TEN-01"]
    assert hard_rules(personal, 30, amount, personal.max_tenure_months + 1) == ["R-TEN-01"]


def test_multiple_hard_rules_reported_once_each(personal: Product) -> None:
    assert hard_rules(personal, 17, Decimal("49999.99"), 61) == ["R-AGE-01", "R-AMT-01", "R-TEN-01"]
    assert hard_rules(personal, 30, Decimal("49999.99"), 61) == ["R-AMT-01", "R-TEN-01"]


@pytest.mark.parametrize(
    ("score", "outcome", "codes"),
    [
        (750, DecisionOutcome.AUTO_APPROVE, ["A-OK-01"]),
        (749, DecisionOutcome.MANUAL_REVIEW, ["R-SCR-02"]),
        (600, DecisionOutcome.MANUAL_REVIEW, ["R-SCR-02"]),
        (599, DecisionOutcome.AUTO_REJECT, ["R-SCR-01"]),
    ],
)
def test_score_bands(
    personal: Product, score: int, outcome: DecisionOutcome, codes: list[str]
) -> None:
    result = decide(personal, [], score)
    assert result.outcome is outcome
    assert result.reason_codes == codes


def test_hard_rule_failure_rejects_regardless_of_score(personal: Product) -> None:
    result = decide(personal, ["R-AGE-01"], 880)
    assert result.outcome is DecisionOutcome.AUTO_REJECT
    assert result.reason_codes == ["R-AGE-01"]
    manual = decide(personal, ["R-AGE-01"], personal.auto_approve_score - 1)
    assert manual.reason_codes == ["R-AGE-01"]


def test_hard_rule_with_low_score_adds_score_code(personal: Product) -> None:
    result = decide(personal, ["R-TEN-01"], 599)
    assert result.outcome is DecisionOutcome.AUTO_REJECT
    assert result.reason_codes == ["R-TEN-01", "R-SCR-01"]


def test_decide_does_not_mutate_or_duplicate(personal: Product) -> None:
    hard = ["R-AMT-01", "R-AMT-01"]
    result = decide(personal, hard, 900)
    assert hard == ["R-AMT-01", "R-AMT-01"]
    assert result.reason_codes == ["R-AMT-01"]


def test_decision_bands_follow_each_products_cutoffs(products: dict[str, Product]) -> None:
    for product in products.values():
        approve, reject = product.auto_approve_score, product.auto_reject_score
        assert decide(product, [], approve).outcome is DecisionOutcome.AUTO_APPROVE
        assert decide(product, [], approve - 1).outcome is DecisionOutcome.MANUAL_REVIEW
        assert decide(product, [], reject).outcome is DecisionOutcome.MANUAL_REVIEW
        assert decide(product, [], reject - 1).outcome is DecisionOutcome.AUTO_REJECT


def test_decision_result_requires_a_reason_code() -> None:
    with pytest.raises(ValidationError):
        DecisionResult(outcome=DecisionOutcome.AUTO_REJECT, reason_codes=[])


def test_decision_result_is_frozen() -> None:
    result = DecisionResult(outcome=DecisionOutcome.AUTO_APPROVE, reason_codes=["A-OK-01"])
    with pytest.raises(ValidationError):
        result.outcome = DecisionOutcome.AUTO_REJECT  # type: ignore[misc]


def test_checklist_returns_required_documents_in_order(products: dict[str, Product]) -> None:
    for product in products.values():
        assert checklist(product) == product.required_documents
    assert [d.document_type for d in checklist(products["VEHICLE"])] == [
        "ID_PROOF",
        "ADDRESS_PROOF",
        "INCOME_PROOF",
        "VEHICLE_QUOTATION",
    ]


def test_checklist_preserves_reordering(personal: Product) -> None:
    reversed_docs = list(reversed(personal.required_documents))
    reordered = personal.model_copy(update={"required_documents": reversed_docs})
    assert checklist(reordered) == reversed_docs


def test_checklist_returns_a_copy(personal: Product) -> None:
    result = checklist(personal)
    result.clear()
    assert len(personal.required_documents) == 4


def test_engine_has_no_product_specific_behaviour(personal: Product) -> None:
    unseen = Product.model_validate(
        {
            "code": "GOLDLOAN",
            "name": "Gold Loan",
            "min_monthly_income": "1000.00",
            "min_age": 25,
            "max_age": 40,
            "min_amount": "10000.00",
            "max_amount": "20000.00",
            "min_tenure_months": 3,
            "max_tenure_months": 9,
            "annual_rate": "7.25",
            "auto_approve_score": 800,
            "auto_reject_score": 650,
            "required_documents": [{"document_type": "GOLD_ASSAY", "label": "Gold assay"}],
        }
    )
    assert check_income(unseen, Decimal("999.99")) == ["R-INC-01"]
    assert hard_rules(unseen, 24, Decimal("10000.00"), 3) == ["R-AGE-01"]
    assert decide(unseen, [], 800).outcome is DecisionOutcome.AUTO_APPROVE
    assert decide(unseen, [], 649).outcome is DecisionOutcome.AUTO_REJECT
    assert [d.document_type for d in checklist(unseen)] == ["GOLD_ASSAY"]
