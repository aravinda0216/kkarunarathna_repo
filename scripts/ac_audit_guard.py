"""Allowlist sandbox for the AC audit agent (used by ac_traceability_audit.py).

The repository is public and the sandbox only starts on a clean working tree, so a file
git tracks holds nothing that is not already public. The agent may:
- Read a git-tracked regular file (tracked symlinks are excluded; the path is resolved);
- Grep or Glob with an explicit path that is a tracked file or a directory holding tracked
  files under SEARCH_ROOTS, and a plain relative pattern (no `..`, absolute paths, braces,
  brackets, `~`, backslashes or dot-segments).
`Sandbox.load` refuses to start when tracked files have uncommitted changes, or when a
search root holds a symlink, an untracked file, or an ignored file other than build noise.
Everything else, including any other tool, is refused. Unit-tested in
scripts/tests/test_ac_audit_guard.py.
"""

from __future__ import annotations

import fnmatch
import subprocess
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

READ_ONLY_TOOLS = ("Read", "Grep", "Glob")
SEARCH_ROOTS = ("backend/src", "backend/tests", "e2e/tests", "specs")
IGNORED_NOISE = (
    "*/__pycache__/*",
    "*.pyc",
    "*-darwin.png",
    "*-win32.png",
    "*.DS_Store",
)
_UNSAFE_PATTERN_CHARS = frozenset("{}[]~\\")
_SYMLINK_MODE = "120000"


class SandboxError(RuntimeError):
    """The repository is not in a state the sandbox can vouch for."""


def _git(repo: Path, command: str, *args: str) -> list[str]:
    """NUL-separated output of `git <command> -z <args>` (no path quoting)."""
    result = subprocess.run(
        ["git", "-C", str(repo), command, "-z", *args],
        check=True,
        capture_output=True,
        text=True,
    )
    return [entry for entry in result.stdout.split("\0") if entry]


def pattern_refusal(pattern: str) -> str | None:
    """Why a relative path or glob is unsafe, or None. Must be a plain relative pattern."""
    if not pattern:
        return None
    if pattern.startswith("/") or PurePosixPath(pattern).is_absolute():
        return "absolute pattern"
    if _UNSAFE_PATTERN_CHARS & set(pattern):
        return "braces, brackets, ~ or backslashes are not allowed"
    for part in PurePosixPath(pattern).parts:
        if part == "..":
            return "parent traversal"
        if part.startswith("."):
            return "dot-file or dot-folder segment"
    return None


def _tracked_regular_files(root: Path) -> frozenset[Path]:
    """Tracked files that are not symlinks and resolve to themselves."""
    files = set()
    for entry in _git(root, "ls-files", "-s"):
        meta, name = entry.split("\t", 1)
        if meta.split()[0] == _SYMLINK_MODE:
            continue
        path = root / name
        if path.resolve() == path:
            files.add(path)
    return frozenset(files)


def _check_root(root: Path, name: str) -> None:
    if any(path.is_symlink() for path in (root / name).rglob("*")):
        raise SandboxError(f"{name} contains a symlink")
    if _git(root, "ls-files", "--others", "--exclude-standard", "--", name):
        raise SandboxError(f"{name} contains untracked files")
    for ignored in _git(
        root, "ls-files", "--others", "--ignored", "--exclude-standard", "--", name
    ):
        if not any(fnmatch.fnmatch(ignored, noise) for noise in IGNORED_NOISE):
            raise SandboxError(f"{name} contains an ignored file: {ignored}")


@dataclass(frozen=True)
class Sandbox:
    repo: Path
    tracked: frozenset[Path]
    searchable: frozenset[Path]

    @classmethod
    def load(cls, repo: Path) -> Sandbox:
        """Build from git; raises SandboxError unless the tree is clean and the roots are safe."""
        root = repo.resolve()
        if _git(root, "status", "--porcelain", "--untracked-files=no"):
            raise SandboxError("tracked files have uncommitted changes; commit or stash first")
        for name in SEARCH_ROOTS:
            _check_root(root, name)
        tracked = _tracked_regular_files(root)
        roots = [root / name for name in SEARCH_ROOTS]
        searchable = {
            parent
            for path in tracked
            for parent in path.parents
            if any(parent.is_relative_to(r) for r in roots)
        }
        searchable |= {p for p in tracked if any(p.is_relative_to(r) for r in roots)}
        return cls(root, tracked, frozenset(searchable))

    def _resolve(self, value: str) -> Path | None:
        if value.startswith("~"):
            return None
        try:
            path = Path(value)
            return (path if path.is_absolute() else self.repo / path).resolve()
        except (OSError, ValueError):  # e.g. an embedded NUL character
            return None

    def read_refusal(self, file_path: object) -> str | None:
        if not isinstance(file_path, str) or not file_path:
            return "file_path is required"
        if self._resolve(file_path) not in self.tracked:
            return "only git-tracked files may be read"
        return None

    def search_refusal(self, path: object, pattern: object) -> str | None:
        """Grep `path`+`glob` or Glob `path`+`pattern`: a searchable path and a safe pattern."""
        if not isinstance(path, str) or not path:
            return f"path is required, inside one of {', '.join(SEARCH_ROOTS)}"
        if self._resolve(path) not in self.searchable:
            return f"search only tracked files or folders inside {', '.join(SEARCH_ROOTS)}"
        if pattern is not None and not isinstance(pattern, str):
            return "pattern must be a string"
        return pattern_refusal(pattern or "")

    def refusal(self, tool: str, tool_input: Mapping[str, object]) -> str | None:
        """Why this tool call is refused, or None to let it run."""
        if tool == "Read":
            return self.read_refusal(tool_input.get("file_path"))
        if tool == "Grep":
            return self.search_refusal(tool_input.get("path"), tool_input.get("glob"))
        if tool == "Glob":
            return self.search_refusal(tool_input.get("path"), tool_input.get("pattern"))
        return f"{tool} is not one of the read-only tools {', '.join(READ_ONLY_TOOLS)}"
