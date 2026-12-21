"""Unit tests for scripts/ac_traceability_audit.py without calling Claude."""

import argparse
import asyncio
from pathlib import Path

import pytest
from ac_audit_guard import Sandbox
from ac_audit_report import ERROR, Verdict
from ac_traceability_audit import (
    Criterion,
    audit_all,
    bounded,
    exit_code,
    load_criteria,
    make_guard,
    parse_args,
    scan_tags,
)


def _tree(root: Path) -> Path:
    (root / "specs").mkdir()
    (root / "specs" / "app_spec.md").write_text(
        "| AC-01 | **Given** a, **then** b | x |\n| AC-02 | Given c | y |\n"
    )
    (root / "specs" / "catalog_spec.md").write_text("covers AC-01 and AC-99\n")
    tests = root / "backend" / "tests"
    (tests / "acceptance").mkdir(parents=True)
    (tests / "architecture").mkdir()
    (tests / "acceptance" / "test_ac01.py").write_text('pytestmark = pytest.mark.ac("AC-01")\n')
    (tests / "architecture" / "test_tags.py").write_text('pytest.mark.ac("AC-02")\n')
    (root / "e2e" / "tests").mkdir(parents=True)
    (root / "e2e" / "tests" / "a.spec.ts").write_text("test('F1 x @AC-02', () => {});\n")
    return root


def test_criteria_and_tags_are_found(tmp_path: Path) -> None:
    root = _tree(tmp_path)
    criteria = load_criteria(root / "specs")
    scan_tags(criteria, root)
    assert criteria["AC-01"].text == "Given a, then b"
    assert criteria["AC-01"].specs == ["catalog_spec.md"]
    assert criteria["AC-01"].tagged == ["backend/tests/acceptance/test_ac01.py"]
    assert criteria["AC-02"].tagged == ["e2e/tests/a.spec.ts"]  # architecture/ excluded


@pytest.mark.parametrize("text", ["0", "-1", "nan", "inf", "2.01"])
def test_bounded_rejects_out_of_range(text: str) -> None:
    with pytest.raises(argparse.ArgumentTypeError):
        bounded(2.0)(text)


def test_bounded_accepts_the_limit() -> None:
    assert bounded(2.0)("2") == 2.0


def test_only_with_an_unknown_ac_is_an_error() -> None:
    with pytest.raises(SystemExit):
        parse_args(["--only", "AC-4"], {"AC-04"})


def test_audit_stops_when_the_run_budget_is_used() -> None:
    criteria = {f"AC-0{n}": Criterion(f"AC-0{n}", "t") for n in range(1, 5)}
    budgets: list[float] = []

    async def run_one(criterion: Criterion, budget: float) -> Verdict:
        budgets.append(budget)
        return Verdict("COVERED", (), "", 1.0)

    verdicts, spent = asyncio.run(audit_all(criteria, run_one, per_ac=1.0, total=2.5))
    assert budgets == [1.0, 1.0, 0.5]
    assert list(verdicts) == ["AC-01", "AC-02", "AC-03"]
    assert spent == 3.0
    assert exit_code(criteria, verdicts) == 1


def test_zero_cost_is_counted_as_zero_not_the_budget() -> None:
    criteria = {"AC-01": Criterion("AC-01", "t")}

    async def run_one(criterion: Criterion, budget: float) -> Verdict:
        return Verdict("COVERED", (), "", 0.0)

    _, spent = asyncio.run(audit_all(criteria, run_one, per_ac=1.0, total=5.0))
    assert spent == 0.0


def test_exit_code_flags_errors() -> None:
    criteria = {"AC-01": Criterion("AC-01", "t")}
    assert exit_code(criteria, {"AC-01": Verdict("COVERED", (), "")}) == 0
    assert exit_code(criteria, {"AC-01": Verdict(ERROR, (), "")}) == 1


def test_guard_denies_refused_and_malformed_calls(tmp_path: Path) -> None:
    sandbox = Sandbox(tmp_path, frozenset({tmp_path / "a.py"}), frozenset())
    guard = make_guard(sandbox)

    def decide(hook_input: dict[str, object]) -> object:
        return asyncio.run(guard(hook_input, None, {"signal": None}))  # type: ignore[arg-type]

    assert decide({"tool_name": "Read", "tool_input": {"file_path": "a.py"}}) == {}
    denied = decide({"tool_name": "Read", "tool_input": {"file_path": "/etc/hosts"}})
    assert denied["hookSpecificOutput"]["permissionDecision"] == "deny"  # type: ignore[index]
    malformed = decide({"tool_name": "Read", "tool_input": "x"})
    assert malformed["hookSpecificOutput"]["permissionDecision"] == "deny"  # type: ignore[index]
