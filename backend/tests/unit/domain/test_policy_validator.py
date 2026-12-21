import copy
import json
from collections.abc import Callable
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest

from src.domain.policy_validator import validate_policy
from src.types.policy_document import PolicyDocument
from src.types.policy_validation import REQUIRED_REASON_CODES

FIXTURE = Path(__file__).parents[2] / "fixtures" / "policy_v1.json"
AGE = "Minimum age must be less than maximum age"
AMT = "Minimum amount must be less than maximum amount"
TEN = "Minimum tenure must be less than maximum tenure"
CUT = "Auto-reject score must be less than auto-approve score"
RNG = "Score must be between 300 and 900"
RATE = "Rate must be greater than 0"
DOCS = "At least one required document is needed"
DUP = "Product code must be unique"

Mutation = Callable[[dict[str, Any]], None]


def triples(doc: Any) -> set[tuple[str | None, str, str]]:
    return {(e.product_code, e.field, e.message) for e in validate_policy(doc)}


def run(mutate: Mutation) -> set[tuple[str | None, str, str]]:
    doc: dict[str, Any] = copy.deepcopy(json.loads(FIXTURE.read_text(encoding="utf-8")))
    mutate(doc)
    return triples(doc)


def prod(doc: dict[str, Any], code: str) -> dict[str, Any]:
    found: dict[str, Any] = next(p for p in doc["products"] if p["code"] == code)
    return found


def setp(target: str, **values: Any) -> Mutation:
    return lambda doc: prod(doc, target).update(values)


def drop(code: str) -> Mutation:
    return lambda doc: doc.update(
        reason_codes=[r for r in doc["reason_codes"] if r["code"] != code]
    )


def test_seed_policy_is_valid() -> None:
    assert run(lambda _doc: None) == set()


def test_accepts_policy_document_instance() -> None:
    doc = PolicyDocument.model_validate(json.loads(FIXTURE.read_text(encoding="utf-8")))
    assert validate_policy(doc) == []


@pytest.mark.parametrize(
    ("mutation", "expected"),
    [
        (setp("PERSONAL", min_age=60, max_age=21), ("PERSONAL", "min_age", AGE)),
        (setp("PERSONAL", min_age=40, max_age=40), ("PERSONAL", "min_age", AGE)),
        (
            setp("PERSONAL", min_amount="1500000.00", max_amount="50000.00"),
            ("PERSONAL", "min_amount", AMT),
        ),
        (
            setp("EDUCATION", min_tenure_months=120, max_tenure_months=12),
            ("EDUCATION", "min_tenure_months", TEN),
        ),
        (
            setp("VEHICLE", auto_reject_score=750, auto_approve_score=700),
            ("VEHICLE", "auto_reject_score", CUT),
        ),
        (
            setp("VEHICLE", auto_reject_score=700, auto_approve_score=700),
            ("VEHICLE", "auto_reject_score", CUT),
        ),
        (setp("PERSONAL", auto_approve_score=950), ("PERSONAL", "auto_approve_score", RNG)),
        (setp("PERSONAL", auto_reject_score=299), ("PERSONAL", "auto_reject_score", RNG)),
        (setp("VEHICLE", annual_rate="0.00"), ("VEHICLE", "annual_rate", RATE)),
        (setp("VEHICLE", annual_rate="-1.00"), ("VEHICLE", "annual_rate", RATE)),
        (setp("EDUCATION", required_documents=[]), ("EDUCATION", "required_documents", DOCS)),
        (setp("VEHICLE", code="PERSONAL"), ("PERSONAL", "code", DUP)),
    ],
)
def test_single_defect(mutation: Mutation, expected: tuple[str, str, str]) -> None:
    assert run(mutation) == {expected}


def test_boundaries_accepted() -> None:
    assert run(setp("PERSONAL", auto_reject_score=300, auto_approve_score=900)) == set()


def test_required_reason_codes_constant() -> None:
    assert sorted(REQUIRED_REASON_CODES) == [
        "A-OK-01",
        "R-AGE-01",
        "R-AMT-01",
        "R-INC-01",
        "R-SCR-01",
        "R-SCR-02",
        "R-TEN-01",
    ]


@pytest.mark.parametrize("code", REQUIRED_REASON_CODES)
def test_missing_required_reason_code(code: str) -> None:
    assert run(drop(code)) == {(None, "reason_codes", f"Required reason code missing: {code}")}


def test_non_required_reason_code_may_be_removed() -> None:
    assert run(drop("R-DOC-01")) == set()


def test_duplicate_reason_code() -> None:
    def mutate(doc: dict[str, Any]) -> None:
        doc["reason_codes"].append(copy.deepcopy(doc["reason_codes"][0]))

    assert run(mutate) == {(None, "reason_codes", "Code already exists: A-OK-01")}


def test_collects_all_errors() -> None:
    def mutate(doc: dict[str, Any]) -> None:
        setp("PERSONAL", min_age=60, max_age=21)(doc)
        setp("VEHICLE", annual_rate="0.00")(doc)
        drop("R-SCR-01")(doc)

    assert run(mutate) == {
        ("PERSONAL", "min_age", AGE),
        ("VEHICLE", "annual_rate", RATE),
        (None, "reason_codes", "Required reason code missing: R-SCR-01"),
    }


def test_shape_errors_reported_inside_result() -> None:
    result = run(setp("PERSONAL", min_age="abc", name=""))
    fields = {(c, f) for c, f, _m in result}
    assert ("PERSONAL", "min_age") in fields
    assert ("PERSONAL", "name") in fields


def test_shape_error_outside_products() -> None:
    result = run(lambda doc: doc["reason_codes"][0].update(customer_message=""))
    assert any(f == "reason_codes" and "customer_message" in m for _c, f, m in result)


def test_non_object_inputs() -> None:
    assert triples([1]) == {(None, "document", "Policy document must be an object")}


def test_unparseable_values_do_not_crash() -> None:
    def mutate(doc: dict[str, Any]) -> None:
        prod(doc, "PERSONAL").update(min_amount="abc", max_amount=True, min_age=True)
        doc["products"].append("not-a-product")
        doc["reason_codes"].append({"code": 5})

    result = run(mutate)
    assert ("PERSONAL", "min_age", AGE) not in result
    assert not any(m == AMT for _c, _f, m in result)


def test_missing_sections() -> None:
    result = triples({"schema_version": 1})
    assert {f for _c, f, _m in result} >= {"products", "reason_codes"}


def test_float_and_missing_code_values_are_left_to_shape_validation() -> None:
    def mutate(doc: dict[str, Any]) -> None:
        prod(doc, "PERSONAL").update(min_amount=1.5)
        del prod(doc, "VEHICLE")["code"]

    result = run(mutate)
    assert ("PERSONAL", "min_amount") in {(c, f) for c, f, _m in result}
    assert (None, "code") in {(c, f) for c, f, _m in result}


def test_decimal_values_in_plain_dict() -> None:
    result = run(setp("PERSONAL", min_amount=Decimal("10.00"), max_amount=Decimal("5.00")))
    assert ("PERSONAL", "min_amount", AMT) in result
