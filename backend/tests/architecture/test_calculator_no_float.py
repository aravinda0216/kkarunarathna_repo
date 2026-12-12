"""AC5 / F148: the calculator module contains no float literals and no float() calls."""

import ast
from pathlib import Path

SOURCE = Path(__file__).parents[2] / "src" / "service" / "emi_calculator.py"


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


def test_emi_calculator_has_no_float() -> None:
    tree = ast.parse(SOURCE.read_text(encoding="utf-8"))
    assert float_violations(tree) == []


def test_scanner_detects_float_literal_and_call() -> None:
    assert float_violations(ast.parse("x = 1.5")) == [1]
    assert float_violations(ast.parse("y = float('2')")) == [1]
    assert float_violations(ast.parse("z = 2")) == []
