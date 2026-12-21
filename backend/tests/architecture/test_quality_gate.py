"""E11-S3 AC6: scripts/ci/quality_gate.py fails on each NFR-13 breach (fixture trees, not src)."""

import importlib.util
import json
import subprocess
import sys
from pathlib import Path
from types import ModuleType

import pytest

REPO = Path(__file__).resolve().parents[3]
GATE = REPO / "scripts" / "ci" / "quality_gate.py"
WORKFLOW_OK = (
    "jobs:\n  typecheck:\n    defaults: { run: { working-directory: backend } }\n"
    "    steps:\n      - run: uv run mypy --strict src tests\n"
)


def load_gate() -> ModuleType:
    spec = importlib.util.spec_from_file_location("quality_gate", GATE)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.path.insert(0, str(GATE.parent))  # the gate imports its sibling mypy_gate module
    try:
        spec.loader.exec_module(module)
    finally:
        sys.path.remove(str(GATE.parent))
    return module


gate = load_gate()


def py_function(name: str, lines: int) -> str:
    """A function of exactly `lines` lines (def line + body + closing return)."""
    body = "".join("    x = 1\n" for _ in range(lines - 2))
    return f"def {name}() -> int:\n{body}    return 1\n"


def ts_function(header: str, lines: int) -> str:
    inner = "".join("  const x = 1;\n" for _ in range(lines - 2))
    return f"{header} {{\n{inner}}}\n"


@pytest.fixture
def tree(tmp_path: Path) -> Path:
    """A passing project: 85% coverage both sides, strict everywhere, small source files."""
    (tmp_path / "backend/src").mkdir(parents=True)
    (tmp_path / "frontend/src").mkdir(parents=True)
    (tmp_path / ".github/workflows").mkdir(parents=True)
    (tmp_path / "backend/src/ok.py").write_text(py_function("fine", 50), encoding="utf-8")
    (tmp_path / "frontend/src/ok.ts").write_text(
        ts_function("function fine()", 50), encoding="utf-8"
    )
    write_coverage(tmp_path, backend=85.0, frontend=85.0)
    (tmp_path / "backend/pyproject.toml").write_text(
        "[tool.mypy]\nstrict = true\n", encoding="utf-8"
    )
    (tmp_path / ".github/workflows/ci.yml").write_text(WORKFLOW_OK, encoding="utf-8")
    (tmp_path / "frontend/tsconfig.json").write_text(
        '/* c */\n{"compilerOptions": {"strict": true,},}\n', encoding="utf-8"
    )
    (tmp_path / "frontend/tsconfig.app.json").write_text(
        '{"extends": "./tsconfig.json"}', encoding="utf-8"
    )
    return tmp_path


def write_coverage(root: Path, *, backend: float, frontend: float) -> None:
    (root / "backend/coverage.xml").write_text(
        f'<coverage line-rate="{backend / 100}" lines-valid="1000" '
        f'lines-covered="{int(backend * 10)}"/>',
        encoding="utf-8",
    )
    (root / "frontend/coverage").mkdir(exist_ok=True)
    (root / "frontend/coverage/coverage-summary.json").write_text(
        json.dumps({"total": {"lines": {"pct": frontend}}}), encoding="utf-8"
    )


def gate_args(root: Path) -> list[str]:
    return [
        "--backend-cov", str(root / "backend/coverage.xml"),
        "--frontend-cov", str(root / "frontend/coverage/coverage-summary.json"),
        "--pyproject", str(root / "backend/pyproject.toml"),
        "--workflow", str(root / ".github/workflows/ci.yml"),
        "--tsconfig-dir", str(root / "frontend"),
        "--backend-src", str(root / "backend/src"),
        "--frontend-src", str(root / "frontend/src"),
    ]  # fmt: skip


def run_gate(root: Path, *extra: str) -> tuple[int, str]:
    violations = gate.run(gate.parse_args([*gate_args(root), *extra]))
    return (1 if violations else 0), "\n".join(violations)


def test_passing_tree_passes_and_main_exits_zero(
    tree: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert run_gate(tree) == (0, "")
    assert gate.main(["--backend-cov", str(tree / "missing.xml")]) == 1
    assert "QUALITY GATE FAIL" in capsys.readouterr().out


def test_backend_coverage_below_80_fails(tree: Path) -> None:
    write_coverage(tree, backend=79.9, frontend=85.0)
    code, out = run_gate(tree)
    assert code == 1
    assert "backend line coverage 79.90%" in out
    assert "frontend" not in out


def test_frontend_coverage_below_80_fails(tree: Path) -> None:
    write_coverage(tree, backend=85.0, frontend=79.0)
    code, out = run_gate(tree)
    assert code == 1
    assert "frontend line coverage 79.00%" in out


def test_exactly_80_percent_passes(tree: Path) -> None:
    write_coverage(tree, backend=80.0, frontend=80.0)
    assert run_gate(tree)[0] == 0


def test_missing_or_corrupt_coverage_report_fails(tree: Path) -> None:
    (tree / "backend/coverage.xml").unlink()
    (tree / "frontend/coverage/coverage-summary.json").write_text("{}", encoding="utf-8")
    code, out = run_gate(tree)
    assert code == 1
    assert "backend coverage report not found" in out
    assert "frontend coverage report unreadable" in out


def test_mypy_without_strict_in_workflow_fails(tree: Path) -> None:
    (tree / ".github/workflows/ci.yml").write_text("  - run: uv run mypy src/\n", encoding="utf-8")
    code, out = run_gate(tree)
    assert code == 1
    assert "mypy is not run with --strict" in out


def test_workflow_without_any_mypy_call_fails(tree: Path) -> None:
    (tree / ".github/workflows/ci.yml").write_text("steps: []\n", encoding="utf-8")
    assert "no job runs exactly" in run_gate(tree)[1]


def test_pyproject_without_mypy_strict_fails(tree: Path) -> None:
    (tree / "backend/pyproject.toml").write_text("[tool.mypy]\nstrict = false\n", encoding="utf-8")
    assert "[tool.mypy] strict is not true" in run_gate(tree)[1]


@pytest.mark.parametrize(
    "content", ['{"compilerOptions": {}}', '{"compilerOptions": {"strict": false}}']
)
def test_tsconfig_without_strict_true_fails(tree: Path, content: str) -> None:
    (tree / "frontend/tsconfig.json").write_text(content, encoding="utf-8")
    code, out = run_gate(tree)
    assert code == 1
    assert '"strict": true is required' in out


def test_a_derived_tsconfig_that_disables_strict_fails(tree: Path) -> None:
    (tree / "frontend/tsconfig.app.json").write_text(
        '{"extends": "./tsconfig.json", "compilerOptions": {"strict": false}}', encoding="utf-8"
    )
    assert "tsconfig.app.json" in run_gate(tree)[1]


def test_python_function_of_51_lines_fails_and_names_the_function(tree: Path) -> None:
    (tree / "backend/src/big.py").write_text(py_function("too_long_handler", 51), encoding="utf-8")
    code, out = run_gate(tree)
    assert code == 1
    assert "too_long_handler has 51 lines" in out
    assert "fine" not in out


def test_python_method_and_async_function_are_measured(tree: Path) -> None:
    method = "class C:\n" + "".join(f"    {line}\n" for line in py_function("m", 51).splitlines())
    (tree / "backend/src/m.py").write_text(method, encoding="utf-8")
    assert "function m has 51 lines" in run_gate(tree)[1]
    (tree / "backend/src/m.py").write_text(
        py_function("a", 51).replace("def", "async def"), encoding="utf-8"
    )
    assert "function a has 51 lines" in run_gate(tree)[1]


def test_python_file_of_301_lines_fails_but_300_passes(tree: Path) -> None:
    (tree / "backend/src/long.py").write_text("x = 1\n" * 301, encoding="utf-8")
    code, out = run_gate(tree)
    assert code == 1
    assert "long.py: file has 301 lines" in out
    (tree / "backend/src/long.py").write_text("x = 1\n" * 300, encoding="utf-8")
    assert run_gate(tree)[0] == 0


@pytest.mark.parametrize(
    ("header", "name"),
    [
        ("function oversized()", "oversized"),
        ("export class A {\n  async loadEverything(a: string): Promise<void>", "loadEverything"),
        ("const buildRows = (a: number): number[] =>", "buildRows"),
        ("export const handler = async () =>", "handler"),
    ],
)
def test_typescript_function_of_51_lines_fails_and_names_it(
    tree: Path, header: str, name: str
) -> None:
    text = ts_function(header, 51)
    if header.startswith("export class"):
        text += "}\n"
    (tree / "frontend/src/big.ts").write_text(text, encoding="utf-8")
    code, out = run_gate(tree)
    assert code == 1
    assert f"function {name} has" in out


def test_typescript_file_of_301_lines_fails_but_specs_are_ignored(tree: Path) -> None:
    (tree / "frontend/src/long.ts").write_text("const x = 1;\n" * 301, encoding="utf-8")
    (tree / "frontend/src/long.spec.ts").write_text("const x = 1;\n" * 400, encoding="utf-8")
    code, out = run_gate(tree)
    assert code == 1
    assert "long.ts: file has 301 lines" in out
    assert "spec" not in out


def test_typescript_scanner_ignores_braces_in_strings_comments_templates_and_regex() -> None:
    source = (
        "function tidy(a: string) {\n"
        '  const s = "}}}{{{";\n'
        "  const t = `${a} } {`;\n"
        "  // } { comment\n"
        "  /* } { */\n"
        "  const r = /[}{]+/g;\n"
        "  if (a) {\n    return 1;\n  } else {\n    return 2;\n  }\n"
        "}\n"
    )
    assert gate.ts_functions(source) == [("tidy", 1, 12)]


def test_control_flow_blocks_are_not_counted_as_functions() -> None:
    source = "function f() {\n" + "if (a) {\n  x();\n}\n" * 30 + "}\n"
    assert [name for name, _, _ in gate.ts_functions(source)] == ["f"]


@pytest.mark.parametrize(
    "flags",
    [["--min-coverage", "70"], ["--max-function-lines", "60"], ["--max-file-lines", "400"]],
)
def test_lowered_thresholds_fail_even_on_a_clean_tree(tree: Path, flags: list[str]) -> None:
    code, out = run_gate(tree, *flags)
    assert code == 1
    assert "floor" in out or "exceeds" in out


def test_tightened_thresholds_are_honoured(tree: Path) -> None:
    code, out = run_gate(tree, "--max-function-lines", "40")
    assert code == 1
    assert "fine has 50 lines (limit 40)" in out


def test_real_tree_workflow_and_config_satisfy_the_strict_checks() -> None:
    """The committed config passes the strict checks (coverage reports are CI artefacts)."""
    assert (
        gate.check_mypy_strict(REPO / "backend/pyproject.toml", REPO / ".github/workflows/ci.yml")
        == []
    )
    assert gate.check_tsconfig_strict(REPO / "frontend") == []


def test_real_tree_has_no_oversized_file_or_function() -> None:
    found = gate.check_lengths(REPO / "backend/src", ".py", 50, 300, label="backend")
    found += gate.check_lengths(REPO / "frontend/src", ".ts", 50, 300, label="frontend")
    assert found == []


def test_ci_workflow_runs_the_gate_after_both_test_jobs() -> None:
    text = (REPO / ".github/workflows/ci.yml").read_text(encoding="utf-8")
    job = text[text.index("\n  quality-gate:") :]
    assert "needs: [backend-test, frontend-test]" in job
    assert "python scripts/ci/quality_gate.py" in job
    assert "--backend-cov backend/coverage.xml" in job
    assert "--frontend-cov frontend/coverage/coverage-summary.json" in job


def test_the_gate_script_exits_0_or_1_when_run_as_ci_runs_it(tree: Path) -> None:
    command = [sys.executable, str(GATE), *gate_args(tree)]
    passing = subprocess.run(command, cwd=REPO, capture_output=True, text=True, check=False)
    assert passing.returncode == 0, passing.stdout + passing.stderr
    (tree / "backend/pyproject.toml").write_text("[tool.mypy]\n", encoding="utf-8")
    failing = subprocess.run(command, cwd=REPO, capture_output=True, text=True, check=False)
    assert failing.returncode == 1
    assert "strict is not true" in failing.stdout + failing.stderr
