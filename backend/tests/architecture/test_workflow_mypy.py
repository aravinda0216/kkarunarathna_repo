"""NFR-13: the quality gate requires a real mypy --strict command over src and tests.

Only command text counts: step names, comments and excluded paths cannot satisfy the rule.
"""

import importlib.util
from pathlib import Path
from types import ModuleType

import pytest

from tests.architecture.test_quality_gate import GATE, gate


def _load_workflow_mypy() -> ModuleType:
    spec = importlib.util.spec_from_file_location("workflow_mypy", GATE.parent / "workflow_mypy.py")
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


workflow_mypy = _load_workflow_mypy()


def _violations(tree: Path, workflow: str) -> list[str]:
    (tree / "pyproject.toml").write_text("[tool.mypy]\nstrict = true\n", encoding="utf-8")
    (tree / "ci.yml").write_text(workflow, encoding="utf-8")
    found: list[str] = gate.check_mypy_strict(tree / "pyproject.toml", tree / "ci.yml")
    return found


NOT_BOTH = "no mypy invocation type-checks both src and tests"


@pytest.mark.parametrize(
    "workflow",
    [
        "  - run: uv run mypy --strict src/\n",
        "  - run: uv run mypy --strict tests\n",
        "  - run: uv run mypy --strict ../scripts\n",
        # Claude's review of PR #12: each of these passed the first version of the rule.
        "  - name: Typecheck - mypy --strict over src and tests\n"
        "    run: uv run mypy --strict src/\n",
        "  - run: uv run mypy --strict src/  # TODO: re-add tests\n",
        "  - run: uv run mypy --strict src tests --exclude tests\n",
        "  - run: uv run mypy --strict src tests --exclude=^tests/\n",
        "  # - run: uv run mypy --strict src tests\n  - run: uv run mypy --strict src\n",
    ],
)
def test_a_mypy_command_that_skips_src_or_tests_fails(tmp_path: Path, workflow: str) -> None:
    assert NOT_BOTH in "\n".join(_violations(tmp_path, workflow))


@pytest.mark.parametrize(
    "workflow",
    [
        "  - run: uv run mypy --strict src tests\n",
        "  - run: uv run mypy --strict ../scripts\n  - run: uv run mypy --strict src/ tests/\n",
        "      - run: |\n          uv run mypy --strict src tests --exclude migrations\n",
        "  - run: uv run --with x==1 mypy --strict --config-file pyproject.toml src tests\n",
    ],
)
def test_one_real_command_over_src_and_tests_is_enough(tmp_path: Path, workflow: str) -> None:
    assert _violations(tmp_path, workflow) == []


def test_every_mypy_command_still_needs_strict(tmp_path: Path) -> None:
    workflow = "  - run: uv run mypy --strict src tests\n  - run: uv run mypy ../scripts\n"
    assert _violations(tmp_path, workflow) == [
        f"{tmp_path / 'ci.yml'}: mypy is not run with --strict: mypy ../scripts"
    ]


def test_mypy_calls_reads_commands_only() -> None:
    text = "- name: mypy --strict src tests\n# mypy src tests\n- run: uv run mypy --strict a  # b\n"
    assert workflow_mypy.mypy_calls(text) == [["--strict", "a"]]


def test_checked_paths_drops_options_their_values_and_exclusions() -> None:
    args = ["--strict", "--config-file", "x.toml", "src/", "tests", "--exclude", "tests/fixtures"]
    assert workflow_mypy.checked_paths(args) == {"src", "tests"}
    assert (
        workflow_mypy.checked_paths(["src", "tests", "--exclude", "("]) == set()
    )  # bad pattern: fail closed
