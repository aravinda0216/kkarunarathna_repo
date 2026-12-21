"""NFR-13: CI must run exactly `uv run mypy --strict src tests` in backend/, unconditionally.

ci.yml is trusted and committed, so the gate requires one exact command rather than parsing
arbitrary shell. Every case below once passed a looser rule (Claude review of PR #12 and the
security and clean-code reviews of 1de6775), or would weaken the check without anyone seeing.
"""

import subprocess
import sys
from pathlib import Path

import pytest

from tests.architecture.test_quality_gate import GATE, REPO, WORKFLOW_OK, gate

STRICT = "[tool.mypy]\nstrict = true\n"
JOB = "jobs:\n  typecheck:\n    defaults: { run: { working-directory: backend } }\n    steps:\n"


def _violations(tmp_path: Path, workflow: str, pyproject: str = STRICT) -> str:
    (tmp_path / "pyproject.toml").write_text(pyproject, encoding="utf-8")
    (tmp_path / "ci.yml").write_text(workflow, encoding="utf-8")
    found: list[str] = gate.check_mypy_strict(tmp_path / "pyproject.toml", tmp_path / "ci.yml")
    return "\n".join(found)


def test_the_exact_command_in_backend_passes(tmp_path: Path) -> None:
    assert _violations(tmp_path, WORKFLOW_OK) == ""


def test_a_step_level_backend_working_directory_passes(tmp_path: Path) -> None:
    workflow = (
        "jobs:\n  typecheck:\n    steps:\n      - run: uv run mypy --strict src tests\n"
        "        working-directory: backend\n"
    )
    assert _violations(tmp_path, workflow) == ""


@pytest.mark.parametrize(
    "steps",
    [
        "      - run: uv run mypy --strict src/\n",
        "      - name: mypy --strict src tests\n        run: uv run mypy --strict src/\n",
        "      - run: uv run mypy --strict src  # tests\n",
        "      - run: uv run mypy --strict src tests --exclude /test_\n",
        '      - run: uv run mypy --strict src tests --exclude "tests"\n',
        "      - run: uv run mypy --strict --always-true src --always-false tests x\n",
        "      - run: uv run mypy --strict --allow-untyped-defs src tests\n",
        "      - run: uv run mypy --strict src tests || true\n",
        "      - run: uv run mypy --strict src tests $EXTRA\n",
        "      - run: |\n          uv run mypy --strict src tests \\\n"
        "            --exclude /test_\n",
        "      - run: echo uv run mypy --strict src tests\n",
        "      - run: cd ../frontend && uv run mypy --strict src tests\n",
        "      # - run: uv run mypy --strict src tests\n",
        "      - run: uv run mypy --strict src tests\n        continue-on-error: true\n",
        "      - if: false\n        run: uv run mypy --strict src tests\n",
        "      - run: uv run mypy --strict src tests\n        working-directory: frontend\n",
    ],
)
def test_anything_but_the_exact_unconditional_command_fails(tmp_path: Path, steps: str) -> None:
    assert "no job runs exactly" in _violations(tmp_path, JOB + steps)


def test_the_command_outside_backend_fails(tmp_path: Path) -> None:
    workflow = "jobs:\n  typecheck:\n    steps:\n      - run: uv run mypy --strict src tests\n"
    assert "no job runs exactly" in _violations(tmp_path, workflow)


@pytest.mark.parametrize(
    ("extra", "problem"),
    [
        ('exclude = "tests/"\n', "[tool.mypy] exclude"),
        ('files = ["src"]\n', "[tool.mypy] files"),
        (
            '[[tool.mypy.overrides]]\nmodule = "tests.*"\nignore_errors = true\n',
            "ignore_errors for tests.*",
        ),
        (
            '[[tool.mypy.overrides]]\nmodule = ["x", "src.api.*"]\nignore_errors = true\n',
            "ignore_errors for x, src.api.*",
        ),
    ],
)
def test_pyproject_settings_that_drop_src_or_tests_fail(
    tmp_path: Path, extra: str, problem: str
) -> None:
    assert problem in _violations(tmp_path, WORKFLOW_OK, STRICT + extra)


def test_ignore_errors_for_a_third_party_module_is_allowed(tmp_path: Path) -> None:
    extra = '[[tool.mypy.overrides]]\nmodule = "alembic.*"\nignore_errors = true\n'
    assert _violations(tmp_path, WORKFLOW_OK, STRICT + extra) == ""


def test_every_other_mypy_command_still_needs_strict(tmp_path: Path) -> None:
    workflow = WORKFLOW_OK + "      - run: uv run mypy ../scripts\n"
    assert "mypy is not run with --strict" in _violations(tmp_path, workflow)


def test_an_unreadable_workflow_is_a_violation_not_a_crash(tmp_path: Path) -> None:
    (tmp_path / "ci.yml").write_bytes(b"\xff\xfe\x00")
    (tmp_path / "pyproject.toml").write_text(STRICT, encoding="utf-8")
    found = gate.check_mypy_strict(tmp_path / "pyproject.toml", tmp_path / "ci.yml")
    assert any("cannot read" in line for line in found)


def test_the_gate_cli_runs_the_way_ci_calls_it() -> None:
    result = subprocess.run(
        [sys.executable, str(GATE), "--help"], cwd=REPO, capture_output=True, text=True, check=False
    )
    assert result.returncode == 0, result.stderr


def test_malformed_overrides_do_not_crash_the_gate(tmp_path: Path) -> None:
    assert _violations(tmp_path, WORKFLOW_OK, STRICT + "overrides = [1, 'x']\n") == ""
