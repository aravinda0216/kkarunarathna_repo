"""AC5 / F148: no domain rule module (EMI, allocation, DPD) contains a float literal or float()."""

import ast
from pathlib import Path

DOMAIN = Path(__file__).parents[2] / "src" / "domain"


def float_violations(tree: ast.AST) -> list[int]:
    return [
        node.lineno
        for node in ast.walk(tree)
        if (isinstance(node, ast.Constant) and isinstance(node.value, float))
        or (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id == "float"
        )
    ]


def test_domain_modules_have_no_float() -> None:
    sources = sorted(DOMAIN.glob("*.py"))
    assert any(path.name == "repayment_rules.py" for path in sources)
    for path in sources:
        assert float_violations(ast.parse(path.read_text(encoding="utf-8"))) == [], path.name


def test_scanner_detects_float_literal_and_call() -> None:
    assert float_violations(ast.parse("x = 1.5")) == [1]
    assert float_violations(ast.parse("y = float('2')")) == [1]
    assert float_violations(ast.parse("z = 2")) == []
