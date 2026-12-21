"""Unit tests for scripts/ac_traceability_audit.py without calling Claude."""

import argparse
import asyncio
from collections.abc import AsyncIterator, Mapping
from pathlib import Path

import claude_agent_sdk
import pytest
from ac_audit_guard import Sandbox
from ac_audit_report import ERROR, Verdict
from ac_traceability_audit import (
    Criterion,
    RunOne,
    audit_all,
    bounded,
    build_options,
    exit_code,
    judge,
    load_criteria,
    main,
    make_guard,
    parse_args,
    scan_tags,
)
from test_ac_audit_guard import git


def _tree(root: Path) -> Path:
    (root / "specs").mkdir(parents=True)
    (root / "specs" / "app_spec.md").write_text(
        "| AC-01 | **Given** a, **then** b | x |\n| AC-02 | Given c | y |\n"
    )
    (root / "specs" / "catalog_spec.md").write_text("covers AC-01 and AC-99\n")
    tests = root / "backend" / "tests"
    (tests / "acceptance").mkdir(parents=True)
    (tests / "architecture").mkdir()
    (tests / "acceptance" / "test_ac01.py").write_text('pytestmark = pytest.mark.ac("AC-01")\n')
    (tests / "architecture" / "test_tags.py").write_text('pytest.mark.ac("AC-02")\n')
    (root / "backend" / "src").mkdir()
    (root / "backend" / "src" / "mod.py").write_text("x = 1\n")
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


def _fixed(cost: float | None) -> RunOne:
    async def run_one(criterion: Criterion, budget: float) -> Verdict:
        return Verdict("COVERED", (), "", cost)

    return run_one


def _criteria(count: int) -> dict[str, Criterion]:
    return {f"AC-0{n}": Criterion(f"AC-0{n}", "t") for n in range(1, count + 1)}


def test_audit_stops_when_the_run_budget_is_used() -> None:
    budgets: list[float] = []
    lines: list[str] = []

    async def run_one(criterion: Criterion, budget: float) -> Verdict:
        budgets.append(budget)
        return Verdict("COVERED", (), "", 1.0)

    criteria = _criteria(4)
    verdicts, spent = asyncio.run(audit_all(criteria, run_one, 1.0, 2.5, lines.append))
    assert budgets == [1.0, 1.0, 0.5]
    assert list(verdicts) == ["AC-01", "AC-02", "AC-03"]
    assert spent == 3.0
    assert "AC-04 not audited" in lines[-1]
    assert exit_code(criteria, verdicts) == 1


def test_zero_cost_is_counted_as_zero_not_the_budget() -> None:
    _, spent = asyncio.run(audit_all(_criteria(1), _fixed(0.0), 1.0, 5.0, lambda _: None))
    assert spent == 0.0


def test_an_exception_in_one_ac_does_not_lose_the_others() -> None:
    async def run_one(criterion: Criterion, budget: float) -> Verdict:
        if criterion.ac == "AC-01":
            raise RuntimeError("CLI not found")
        return Verdict("PARTIAL", (), "", 0.1)

    verdicts, _ = asyncio.run(audit_all(_criteria(2), run_one, 1.0, 5.0, lambda _: None))
    assert verdicts["AC-01"].verdict == ERROR
    assert "RuntimeError" in verdicts["AC-01"].gaps
    assert verdicts["AC-02"].verdict == "PARTIAL"


def test_exit_code_flags_errors() -> None:
    criteria = _criteria(1)
    assert exit_code(criteria, {"AC-01": Verdict("COVERED", (), "")}) == 0
    assert exit_code(criteria, {"AC-01": Verdict(ERROR, (), "")}) == 1


def _decision(sandbox: Sandbox, hook_input: Mapping[str, object]) -> str | None:
    guard = make_guard(sandbox)
    pending = guard(hook_input, None, {"signal": None})  # type: ignore[arg-type]
    result: Mapping[str, Mapping[str, object]] = asyncio.run(pending)  # type: ignore[arg-type]
    specific = result.get("hookSpecificOutput")
    return None if specific is None else str(specific.get("permissionDecision"))


def test_guard_allows_denies_and_fails_closed(tmp_path: Path) -> None:
    sandbox = Sandbox(tmp_path, frozenset({tmp_path / "a.py"}), frozenset())
    assert _decision(sandbox, {"tool_name": "Read", "tool_input": {"file_path": "a.py"}}) is None
    outside = {"tool_name": "Read", "tool_input": {"file_path": "/etc/hosts"}}
    assert _decision(sandbox, outside) == "deny"
    assert _decision(sandbox, {"tool_name": "Read", "tool_input": "x"}) == "deny"
    answer = {"tool_name": "StructuredOutput", "tool_input": {"verdict": "COVERED"}}
    assert _decision(sandbox, answer) is None


def test_guard_denies_when_the_sandbox_raises(tmp_path: Path) -> None:
    class Broken(Sandbox):
        def refusal(self, tool: str, tool_input: Mapping[str, object]) -> str | None:
            raise ValueError("boom")

    broken = Broken(tmp_path, frozenset(), frozenset())
    assert _decision(broken, {"tool_name": "Read", "tool_input": {"file_path": "a"}}) == "deny"


def test_only_run_writes_the_partial_report_and_keeps_the_full_one(
    tmp_path: Path,
) -> None:
    root = _tree(tmp_path / "repo")
    full = root / "specs" / "reviews" / "ac-traceability.md"
    full.parent.mkdir()
    full.write_text("previous full report\n")
    git(root, "init", "-q")
    git(root, "add", ".")
    git(root, "commit", "-q", "-m", "fixture")

    code = asyncio.run(main(["--only", "AC-01"], root, lambda repo, model: _fixed(0.0)))
    partial = root / "specs" / "reviews" / "ac-traceability-partial.md"
    assert code == 0
    assert full.read_text() == "previous full report\n"
    assert "| AC-01 | COVERED |" in partial.read_text()
    assert "AC-02" not in partial.read_text()


def _result(structured: object, subtype: str = "success") -> claude_agent_sdk.ResultMessage:
    return claude_agent_sdk.ResultMessage(
        subtype=subtype,
        duration_ms=1,
        duration_api_ms=1,
        is_error=False,
        num_turns=1,
        session_id="s",
        total_cost_usd=0.25,
        structured_output=structured,
    )


def _judge_with(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, message: claude_agent_sdk.ResultMessage
) -> Verdict:
    async def fake_query(**_: object) -> AsyncIterator[claude_agent_sdk.ResultMessage]:
        yield message

    monkeypatch.setattr(claude_agent_sdk, "query", fake_query)
    options = build_options(Sandbox(tmp_path, frozenset(), frozenset()), None, 1.0)
    return asyncio.run(judge(Criterion("AC-01", "t"), options))


def test_judge_names_the_subtype_when_no_answer_came_back(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    verdict = _judge_with(monkeypatch, tmp_path, _result(None, "error_max_turns"))
    assert verdict.verdict == ERROR
    assert "error_max_turns" in verdict.gaps
    assert verdict.cost_usd == 0.25


def test_judge_parses_the_structured_answer(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    answer = {"verdict": "COVERED", "tests": [{"location": "a::t", "verifies": "x"}], "gaps": ""}
    verdict = _judge_with(monkeypatch, tmp_path, _result(answer))
    assert verdict.verdict == "COVERED"
    assert verdict.tests[0].location == "a::t"
