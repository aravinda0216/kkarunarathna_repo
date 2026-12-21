"""Unit tests for scripts/ac_audit_guard.py: the allowlist sandbox, including every bypass
found in review (wildcard before `..`, glob-shaped secret names, symlinks, missing paths)."""

import subprocess
from pathlib import Path

import pytest
from ac_audit_guard import Sandbox, SandboxError, pattern_refusal


def _git(repo: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True)


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    """A tiny git repo: tracked tests and specs, an untracked .env, a key, a symlink to it."""
    root = tmp_path / "repo"
    (root / "backend" / "tests").mkdir(parents=True)
    (root / "backend" / "src").mkdir(parents=True)
    (root / "e2e" / "tests").mkdir(parents=True)
    (root / "specs").mkdir()
    (root / "backend" / "tests" / "test_a.py").write_text("x = 1\n")
    (root / "specs" / "app_spec.md").write_text("| AC-01 | text |\n")
    (root / "README.md").write_text("readme\n")
    (root / ".gitignore").write_text(".env\nserver.key\nlinks/\n")
    (root / ".env").write_text("TOKEN=synthetic\n")
    (root / "server.key").write_text("synthetic\n")
    (root / "links").mkdir()
    (root / "links" / "env").symlink_to(root / ".env")
    _git(root, "init", "-q")
    _git(root, "add", ".")
    return root


@pytest.fixture
def sandbox(repo: Path) -> Sandbox:
    return Sandbox.load(repo)


def test_tracked_files_can_be_read(sandbox: Sandbox, repo: Path) -> None:
    assert sandbox.refusal("Read", {"file_path": "backend/tests/test_a.py"}) is None
    assert sandbox.refusal("Read", {"file_path": str(repo / "README.md")}) is None


@pytest.mark.parametrize(
    "file_path",
    [
        ".env",
        "server.key",
        "links/env",  # symlink to an untracked secret
        "*/../../../../../../../etc/passwd",  # wildcard before ..
        "[x]/../../../../../../etc/hosts",
        "/etc/hosts",
        "~/.ssh/id_ed25519",
        "backend/tests",  # a directory is not a tracked file
        "",
    ],
)
def test_everything_else_is_refused_for_read(sandbox: Sandbox, file_path: str) -> None:
    assert sandbox.refusal("Read", {"file_path": file_path}) is not None


def test_read_without_file_path_is_refused(sandbox: Sandbox) -> None:
    assert sandbox.refusal("Read", {}) is not None


@pytest.mark.parametrize(
    ("tool", "tool_input"),
    [
        ("Grep", {"pattern": "AC-04", "path": "backend/tests"}),
        ("Grep", {"pattern": "AC-04", "path": "specs", "glob": "*.md"}),
        ("Glob", {"path": "e2e/tests", "pattern": "**/*.spec.ts"}),
        ("Glob", {"path": "backend/tests", "pattern": "test_ac*.py"}),
        (
            "Grep",
            {"pattern": "/etc/passwd|AC-04", "path": "backend/src"},
        ),  # regex, not a path
    ],
)
def test_searches_inside_the_allowed_roots_run(
    sandbox: Sandbox, tool: str, tool_input: dict[str, str]
) -> None:
    assert sandbox.refusal(tool, tool_input) is None


@pytest.mark.parametrize(
    ("tool", "tool_input"),
    [
        ("Grep", {"pattern": "TOKEN"}),  # no path: would search the whole repo
        ("Grep", {"pattern": "x", "path": "."}),
        ("Grep", {"pattern": "x", "path": "/etc"}),
        ("Grep", {"pattern": "x", "path": "{a}/../../../../etc"}),
        ("Grep", {"pattern": "x", "path": "backend/tests", "glob": "../../**"}),
        ("Grep", {"pattern": "x", "path": "backend/tests", "glob": ".e[n]v*"}),
        ("Grep", {"pattern": "x", "path": "backend/tests", "glob": "{.env,a}"}),
        ("Grep", {"pattern": "x", "path": "backend/tests", "glob": "**/.cl*/**"}),
        ("Glob", {"pattern": "**/*.py"}),
        ("Glob", {"path": "backend/tests", "pattern": "**/../../../../etc/passwd"}),
        ("Glob", {"path": "backend/tests", "pattern": "/home/**/*.py"}),
        ("Glob", {"path": "backend/tests", "pattern": ".git/config"}),
        ("Bash", {"command": "env"}),
        ("Agent", {}),
        ("mcp__x__read", {"path": "backend/tests"}),
    ],
)
def test_unsafe_tool_calls_are_refused(
    sandbox: Sandbox, tool: str, tool_input: dict[str, str]
) -> None:
    assert sandbox.refusal(tool, tool_input) is not None


def test_sandbox_refuses_to_start_with_a_symlink_in_a_search_root(repo: Path) -> None:
    (repo / "backend" / "tests" / "etc").symlink_to("/etc")
    with pytest.raises(SandboxError, match="symlink"):
        Sandbox.load(repo)


def test_sandbox_refuses_to_start_with_an_untracked_file_in_a_search_root(
    repo: Path,
) -> None:
    (repo / "specs" / "notes.md").write_text("stray\n")
    with pytest.raises(SandboxError, match="untracked"):
        Sandbox.load(repo)


@pytest.mark.parametrize("pattern", ["", "*.py", "**/test_*.py", "stories/E9-S3.spec.ts"])
def test_plain_relative_patterns_are_safe(pattern: str) -> None:
    assert pattern_refusal(pattern) is None
