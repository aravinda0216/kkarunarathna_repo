"""Shape errors from validate_policy: unknown keys are never echoed (learned rule 1)."""

import copy
import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from src.types.policy_validation import validate_policy

FIXTURE = Path(__file__).parents[2] / "fixtures" / "policy_v1.json"
KEY = "ABCDE1234F"
EXTRA = "Extra inputs are not permitted"


def _errors(mutate: Callable[[dict[str, Any]], None]) -> list[tuple[str | None, str, str]]:
    doc: dict[str, Any] = copy.deepcopy(json.loads(FIXTURE.read_text(encoding="utf-8")))
    mutate(doc)
    return [(e.product_code, e.field, e.message) for e in validate_policy(doc)]


def _first_code(doc: dict[str, Any]) -> str:
    code: str = doc["products"][0]["code"]
    return code


@pytest.mark.parametrize(
    ("mutate", "expected"),
    [
        (lambda d: d.update({KEY: 1}), (None, "document", f"document: {EXTRA}")),
        (lambda d: d["products"][0].update({KEY: 1}), ("<first>", "product", EXTRA)),
        (
            lambda d: d["products"][0]["required_documents"][0].update({KEY: 1}),
            ("<first>", "required_documents", EXTRA),
        ),
        (
            lambda d: d["reason_codes"][0].update({KEY: 1}),
            (None, "reason_codes", f"reason_codes.0: {EXTRA}"),
        ),
        (
            lambda d: d["products"][0].update({"code": None, KEY: 1}),
            (None, "products", f"products.0: {EXTRA}"),
        ),
    ],
    ids=["top-level", "product", "nested-in-product", "reason-code", "product-without-code"],
)
def test_unknown_key_is_reported_at_its_parent(
    mutate: Callable[[dict[str, Any]], None], expected: tuple[str | None, str, str]
) -> None:
    code = _first_code(json.loads(FIXTURE.read_text(encoding="utf-8")))
    want = (code if expected[0] == "<first>" else expected[0], *expected[1:])
    errors = _errors(mutate)
    assert want in errors
    assert all(KEY not in "".join(str(part) for part in error) for error in errors)


def test_non_object_product_keeps_its_position() -> None:
    errors = _errors(lambda d: d["products"].append("x"))
    assert any(e[1] == "products" and e[2].startswith("products.") for e in errors), errors
