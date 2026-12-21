"""Unit tests for scripts/ac_audit_guard.py: the allowlist sandbox, including every bypass
found in review (wildcard before `..`, glob-shaped secret names, symlinks, missing paths,
ignored files named directly, uncommitted edits, NUL bytes)."""

import subprocess
from pathlib import Path

import pytest
from ac_audit_guard import Sandbox, SandboxError, is_build_noise, pattern_refusal

GIT_ID = ("-c", "user.name=audit-test", "-c", "user.email=audit-test@example.invalid")


def git(repo: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(repo), *GIT_ID, *args], check=True, capture_output=True)


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    """A committed git repo: tracked tests and specs, an ignored .env and key at the top
    level, a pyc in a search root (allowed build noise) and an ignored symlink to .env."""
    root = tmp_path / "repo"
    for folder in ("backend/tests/unit", "backend/src", "e2e/tests", "specs", "links"):
        (root / folder).mkdir(parents=True)
    (root / "backend/tests/unit/test_a.py").write_text("x = 1\n")
    (root / "backend/src/mod.py").write_text("y = 2\n")
    (root / "e2e/tests/a.spec.ts").write_text("// e2e\n")
    (root / "specs/app_spec.md").write_text("| AC-01 | text |\n")
    (root / "README.md").write_text("readme\n")
    (root / ".gitignore").write_text(
        ".env\nserver.key\nlinks/\n__pycache__/\nbuild/\n.DS_Store\n"
        "e2e/tests/visual/*-snapshots/*-darwin.png\n"
    )
    (root / ".env").write_text("TOKEN=synthetic\n")
    (root / "server.key").write_text("synthetic\n")
    (root / "links/env").symlink_to(root / ".env")
    (root / "backend/src/__pycache__").mkdir()
    (root / "backend/src/__pycache__/mod.cpython-312.pyc").write_bytes(b"\0")
    (root / "backend/src/__pycache__/other.cpython-312.pyc").write_bytes(b"\0")
    git(root, "init", "-q")
    git(root, "add", ".")
    git(root, "commit", "-q", "-m", "fixture")
    return root


@pytest.fixture
def sandbox(repo: Path) -> Sandbox:
    return Sandbox.load(repo)


def test_tracked_files_can_be_read(sandbox: Sandbox, repo: Path) -> None:
    assert sandbox.refusal("Read", {"file_path": "backend/tests/unit/test_a.py"}) is None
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
        "README.md\x00x",  # NUL byte: refused, never raises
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
        ("Grep", {"pattern": "AC-04", "path": "backend/tests/unit/test_a.py"}),
        ("Grep", {"pattern": "AC-04", "path": "specs", "glob": "*.md"}),
        ("Glob", {"path": "e2e/tests", "pattern": "**/*.spec.ts"}),
        ("Glob", {"path": "backend/tests", "pattern": "**/test_*.py"}),
        (
            "Grep",
            {"pattern": "/etc/passwd|AC-04", "path": "backend/src"},
        ),  # regex, not a path
    ],
)
def test_searches_of_tracked_paths_in_the_roots_run(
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
        ("Grep", {"pattern": ".", "path": "backend/src/__pycache__"}),  # ignored folder
        (
            "Grep",
            {"pattern": ".", "path": "backend/src/__pycache__/mod.cpython-312.pyc"},
        ),
        ("Grep", {"pattern": ".", "path": "specs/.env"}),  # named ignored file
        ("Grep", {"pattern": ".", "path": "backend/src\x00"}),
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
        ("mcp__x__StructuredOutput", {}),
        ("structuredoutput", {}),
        ("StructuredOutput ", {}),
        ("StructuredOutputX", {}),
    ],
)
def test_unsafe_tool_calls_are_refused(
    sandbox: Sandbox, tool: str, tool_input: dict[str, str]
) -> None:
    assert sandbox.refusal(tool, tool_input) is not None


def test_the_structured_output_tool_is_allowed(sandbox: Sandbox) -> None:
    """The CLI delivers --json-schema answers through this tool; blocking it loses them."""
    assert sandbox.refusal("StructuredOutput", {"verdict": "COVERED"}) is None


def test_tracked_symlinks_are_not_readable(repo: Path) -> None:
    (repo / "README.link").symlink_to(repo / "server.key")
    git(repo, "add", "-f", "README.link")
    git(repo, "commit", "-q", "-m", "tracked symlink")
    sandbox = Sandbox.load(repo)
    assert sandbox.refusal("Read", {"file_path": "README.link"}) is not None


def test_refuses_to_start_with_uncommitted_changes(repo: Path) -> None:
    (repo / "README.md").write_text("TOKEN=pasted by accident\n")
    with pytest.raises(SandboxError, match="uncommitted"):
        Sandbox.load(repo)


def test_refuses_to_start_with_staged_but_uncommitted_changes(repo: Path) -> None:
    (repo / "README.md").write_text("TOKEN=staged by accident\n")
    git(repo, "add", "README.md")
    with pytest.raises(SandboxError, match="uncommitted"):
        Sandbox.load(repo)


@pytest.mark.parametrize("flag", ["--assume-unchanged", "--skip-worktree"])
def test_refuses_to_start_with_hidden_change_index_flags(repo: Path, flag: str) -> None:
    git(repo, "update-index", flag, "README.md")
    with pytest.raises(SandboxError, match="assume-unchanged or skip-worktree"):
        Sandbox.load(repo)


def test_build_noise_in_a_search_root_is_tolerated(repo: Path) -> None:
    snapshots = repo / "e2e/tests/visual/visual.spec.ts-snapshots"
    snapshots.mkdir(parents=True)
    (snapshots / "catalogue-visual-360px-darwin.png").write_bytes(b"\x89PNG")
    (repo / "specs/.DS_Store").write_bytes(b"\0")
    Sandbox.load(repo)


@pytest.mark.parametrize(
    "path",
    [
        "specs/__pycache__/prod.env",  # ignored via __pycache__/, but not bytecode
        "specs/build/creds-darwin.png",  # ignored via build/, not a visual snapshot
    ],
)
def test_secrets_named_like_noise_still_stop_the_sandbox(repo: Path, path: str) -> None:
    (repo / path).parent.mkdir(parents=True)
    (repo / path).write_text("TOKEN=synthetic\n")
    with pytest.raises(SandboxError, match="ignored file"):
        Sandbox.load(repo)


@pytest.mark.parametrize(
    ("path", "noise"),
    [
        ("backend/src/pkg/__pycache__/mod.cpython-312.pyc", True),
        ("specs/design/.DS_Store", True),
        ("e2e/tests/visual/visual.spec.ts-snapshots/a-360px-darwin.png", True),
        ("specs/__pycache__/prod.env", False),
        ("specs/x.DS_Store", False),
        ("specs/build/a-darwin.png", False),
        ("e2e/tests/visual/a-darwin.png", False),
    ],
)
def test_is_build_noise(path: str, noise: bool) -> None:
    assert is_build_noise(path) is noise


def test_refuses_to_start_with_a_symlink_in_a_search_root(repo: Path) -> None:
    (repo / "backend/tests/etc").symlink_to("/etc")
    with pytest.raises(SandboxError, match="symlink"):
        Sandbox.load(repo)


def test_refuses_to_start_with_an_untracked_file_in_a_search_root(repo: Path) -> None:
    (repo / "specs/notes.md").write_text("stray\n")
    with pytest.raises(SandboxError, match="untracked"):
        Sandbox.load(repo)


def test_refuses_to_start_with_an_ignored_secret_in_a_search_root(repo: Path) -> None:
    (repo / "specs/.env").write_text("TOKEN=synthetic\n")
    with pytest.raises(SandboxError, match="ignored file"):
        Sandbox.load(repo)


@pytest.mark.parametrize("pattern", ["", "*.py", "**/test_*.py", "stories/E9-S3.spec.ts"])
def test_plain_relative_patterns_are_safe(pattern: str) -> None:
    assert pattern_refusal(pattern) is None
