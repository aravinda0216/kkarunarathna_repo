"""NFR-13: CI must run exactly `uv run mypy --strict src tests` in backend/, unconditionally.

ci.yml is trusted and committed, so the gate requires one exact command rather than parsing
arbitrary shell. Every case below once passed a looser rule (Claude review of PR #12 and the
security and clean-code reviews of 1de6775), or would weaken the check without anyone seeing.
"""

from pathlib import Path

import pytest

from tests.architecture.test_quality_gate import WORKFLOW_OK, gate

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
        # Third review of PR #12: quoted keys and shell: overrides passed the gate.
        '      - run: uv run mypy --strict src tests\n        "continue-on-error": true\n',
        # Fourth review of PR #12: env (BASH_FUNC_uv%%, BASH_ENV) can turn uv into a no-op.
        "      - run: uv run mypy --strict src tests\n        env: { FOO: x }\n",
        "      - 'if': false\n        run: uv run mypy --strict src tests\n",
        "      - { run: uv run mypy --strict src tests, continue-on-error: true }\n",
    ],
)
def test_anything_but_the_exact_unconditional_command_fails(tmp_path: Path, steps: str) -> None:
    assert "no job runs exactly" in _violations(tmp_path, JOB + steps)


def test_the_command_outside_backend_fails(tmp_path: Path) -> None:
    workflow = "jobs:\n  typecheck:\n    steps:\n      - run: uv run mypy --strict src tests\n"
    assert "no job runs exactly" in _violations(tmp_path, workflow)


def test_the_repo_s_own_mypy_settings_are_allowed(tmp_path: Path) -> None:
    settings = 'python_version = "3.12"\nplugins = ["pydantic.mypy"]\nmypy_path = "."\n'
    assert (
        _violations(tmp_path, WORKFLOW_OK, STRICT + settings + "explicit_package_bases = true\n")
        == ""
    )


def test_a_commented_working_directory_does_not_count(tmp_path: Path) -> None:
    workflow = (
        "jobs:\n  typecheck:\n    # working-directory: backend\n    steps:\n"
        "      - run: uv run mypy --strict src tests\n"
    )
    assert "no job runs exactly" in _violations(tmp_path, workflow)


@pytest.mark.parametrize(
    ("extra", "problem"),
    [
        ('exclude = "tests/"\n', "[tool.mypy] sets exclude"),
        ('files = ["src"]\n', "[tool.mypy] sets files"),
        ("ignore_errors = true\n", "[tool.mypy] sets ignore_errors"),
        ('disable_error_code = ["no-untyped-def"]\n', "[tool.mypy] sets disable_error_code"),
        (
            '[[tool.mypy.overrides]]\nmodule = "tests.*"\nignore_errors = true\n',
            "override for tests.* sets ignore_errors",
        ),
        (
            '[[tool.mypy.overrides]]\nmodule = ["x", "src.api.*"]\ndisallow_untyped_defs = false\n',
            "override for x, src.api.* sets disallow_untyped_defs",
        ),
        (
            '[[tool.mypy.overrides]]\nmodule = "*"\nfollow_imports = "skip"\n',
            "override for * sets follow_imports",
        ),
        ("strict = false\n", "strict is not true"),
    ],
)
def test_pyproject_settings_that_weaken_src_or_tests_fail(
    tmp_path: Path, extra: str, problem: str
) -> None:
    pyproject = STRICT + extra if extra != "strict = false\n" else "[tool.mypy]\n" + extra
    assert problem in _violations(tmp_path, WORKFLOW_OK, pyproject)


@pytest.mark.parametrize(
    "pyproject",
    [
        "[tool]\nmypy = 1\n",
        "tool = 1\n",
        STRICT + "overrides = [1, 'x']\n",
        STRICT + 'overrides = "x"\n',
        STRICT + "[[tool.mypy.overrides]]\nmodule = 5\nignore_errors = true\n",
        STRICT + "[[tool.mypy.overrides]]\nmodule = [1]\nignore_errors = true\n",
    ],
)
def test_malformed_mypy_settings_are_violations_not_crashes(tmp_path: Path, pyproject: str) -> None:
    assert _violations(tmp_path, WORKFLOW_OK, pyproject) != ""


def test_overrides_may_relax_third_party_modules_or_skip_missing_stubs(tmp_path: Path) -> None:
    extra = (
        '[[tool.mypy.overrides]]\nmodule = "alembic.*"\nignore_errors = true\n'
        '[[tool.mypy.overrides]]\nmodule = "src.*"\nignore_missing_imports = true\n'
    )
    assert _violations(tmp_path, WORKFLOW_OK, STRICT + extra) == ""


@pytest.mark.parametrize("name", ["mypy.ini", ".mypy.ini"])
def test_a_config_file_that_mypy_reads_before_pyproject_fails(tmp_path: Path, name: str) -> None:
    (tmp_path / name).write_text("[mypy]\nignore_errors = True\n", encoding="utf-8")
    assert f"{name} would override" in _violations(tmp_path, WORKFLOW_OK)


def test_a_setup_cfg_mypy_section_fails_to_keep_one_source_of_settings(tmp_path: Path) -> None:
    content = "[metadata]\nname = x\n[mypy-src.*]\nignore_errors = True\n"
    (tmp_path / "setup.cfg").write_text(content, encoding="utf-8")
    assert "setup.cfg has a mypy section" in _violations(tmp_path, WORKFLOW_OK)


@pytest.mark.parametrize("content", [b"no section header\n", b"[a]\n[a]\n", b"[a]\n\xff\n"])
def test_an_unreadable_setup_cfg_is_a_violation(tmp_path: Path, content: bytes) -> None:
    (tmp_path / "setup.cfg").write_bytes(content)
    assert "cannot read" in _violations(tmp_path, WORKFLOW_OK)


def test_without_a_workflow_only_pyproject_is_checked(tmp_path: Path) -> None:
    (tmp_path / "pyproject.toml").write_text("[tool.mypy]\n", encoding="utf-8")
    found = gate.check_mypy_strict(tmp_path / "pyproject.toml", None)
    assert found == [f"{tmp_path / 'pyproject.toml'}: [tool.mypy] strict is not true"]


def test_a_setup_cfg_without_mypy_settings_is_fine(tmp_path: Path) -> None:
    (tmp_path / "setup.cfg").write_text("[flake8]\nmax-line-length = 100\n", encoding="utf-8")
    assert _violations(tmp_path, WORKFLOW_OK) == ""


@pytest.mark.parametrize(
    "line",
    ["      - run: uv run mypy ../scripts\n", "      - run: uv run mypy;echo\n",
     "      - run: uv run mypy ../scripts  # --strict\n"],
)  # fmt: skip
def test_every_other_mypy_command_still_needs_strict(tmp_path: Path, line: str) -> None:
    assert "mypy is not run with --strict" in _violations(tmp_path, WORKFLOW_OK + line)


def test_a_step_named_after_mypy_is_not_a_mypy_command(tmp_path: Path) -> None:
    workflow = WORKFLOW_OK + "      - name: Type-check with mypy\n        run: echo done\n"
    assert _violations(tmp_path, workflow) == ""


def test_an_unreadable_workflow_names_the_file(tmp_path: Path) -> None:
    (tmp_path / "ci.yml").write_bytes(b"\xff\xfe\x00")
    (tmp_path / "pyproject.toml").write_text(STRICT, encoding="utf-8")
    found = gate.check_mypy_strict(tmp_path / "pyproject.toml", tmp_path / "ci.yml")
    assert found[0].startswith(f"cannot read {tmp_path / 'ci.yml'}:")


@pytest.mark.parametrize(
    "workflow",
    [
        "jobs:\n  typecheck:\n"
        '    defaults: { run: { working-directory: backend, shell: "true {0}" } }\n'
        "    steps:\n      - run: uv run mypy --strict src tests\n",
        "defaults:\n  run:\n    shell: true {0}\n" + WORKFLOW_OK,
        WORKFLOW_OK + "        shell: true {0}\n",
    ],
)
def test_a_shell_override_anywhere_in_the_workflow_fails(tmp_path: Path, workflow: str) -> None:
    assert "shell:" in _violations(tmp_path, workflow)


def test_env_on_the_mypy_job_fails(tmp_path: Path) -> None:
    workflow = WORKFLOW_OK.replace("    steps:", "    env:\n      FOO: x\n    steps:")
    assert "no job runs exactly" in _violations(tmp_path, workflow)


@pytest.mark.parametrize("key", ["BASH_ENV", '"BASH_FUNC_uv%%"', "ENV"])
def test_a_workflow_level_bash_startup_variable_fails(tmp_path: Path, key: str) -> None:
    workflow = f"env:\n  {key}: x\n" + WORKFLOW_OK
    assert "can replace what the shell runs" in _violations(tmp_path, workflow)


def test_a_bash_startup_variable_on_the_mypy_step_fails(tmp_path: Path) -> None:
    workflow = WORKFLOW_OK + '        env: { "BASH_FUNC_uv%%": "() { :; }" }\n'
    assert "can replace what the shell runs" in _violations(tmp_path, workflow)


def test_env_on_other_jobs_is_fine(tmp_path: Path) -> None:
    workflow = WORKFLOW_OK + "  other:\n    steps:\n      - run: make\n        env: { CI: x }\n"
    assert _violations(tmp_path, workflow) == ""


@pytest.mark.parametrize(
    "line",
    ["      - run: .venv/bin/mypy ../scripts\n", "      - run: uv run dmypy run -- src\n"],
)
def test_mypy_by_path_or_daemon_still_needs_strict(tmp_path: Path, line: str) -> None:
    assert "mypy is not run with --strict" in _violations(tmp_path, WORKFLOW_OK + line)


def test_an_unreadable_workflow_still_reports_pyproject_problems(tmp_path: Path) -> None:
    (tmp_path / "ci.yml").write_bytes(b"\xff\xfe\x00")
    (tmp_path / "pyproject.toml").write_text("[tool.mypy]\n", encoding="utf-8")
    found = "\n".join(gate.check_mypy_strict(tmp_path / "pyproject.toml", tmp_path / "ci.yml"))
    assert "strict is not true" in found
    assert f"cannot read {tmp_path / 'ci.yml'}" in found


@pytest.mark.parametrize("content", [b"\xff\xfe", b"strict = ["])
def test_an_unreadable_pyproject_names_the_file(tmp_path: Path, content: bytes) -> None:
    (tmp_path / "pyproject.toml").write_bytes(content)
    (tmp_path / "ci.yml").write_text(WORKFLOW_OK, encoding="utf-8")
    found = gate.check_mypy_strict(tmp_path / "pyproject.toml", tmp_path / "ci.yml")
    assert found[0].startswith(f"cannot read {tmp_path / 'pyproject.toml'}:")
