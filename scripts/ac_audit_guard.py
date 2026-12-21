"""Allowlist sandbox for the AC audit agent (used by ac_traceability_audit.py).

The repository is public, so a file git already tracks is already public. The agent may:
- Read a file only if its fully resolved path (symlinks followed) is a git-tracked file;
- Grep or Glob only inside SEARCH_ROOTS, each of which must contain no symlink and no
  untracked, non-ignored file (checked when the sandbox is built; it refuses to start
  otherwise), with a relative pattern free of `..`, braces, brackets and dot-segments.
Everything else, including any other tool, is refused. Pure logic, unit-tested in
scripts/tests/test_ac_audit_guard.py.
"""

from __future__ import annotations

import subprocess
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

READ_ONLY_TOOLS = ("Read", "Grep", "Glob")
SEARCH_ROOTS = ("backend/src", "backend/tests", "e2e/tests", "specs")
_UNSAFE_PATTERN_CHARS = frozenset("{}[]~\\")


class SandboxError(RuntimeError):
    """The repository is not in a state the sandbox can vouch for."""


def _git_lines(repo: Path, *args: str) -> list[str]:
    result = subprocess.run(
        ["git", "-C", str(repo), *args], check=True, capture_output=True, text=True
    )
    return [line for line in result.stdout.splitlines() if line]


def pattern_refusal(pattern: str) -> str | None:
    """Why a Glob pattern / Grep glob is unsafe, or None. Patterns must be plain relative globs."""
    if not pattern:
        return None
    if pattern.startswith("/") or PurePosixPath(pattern).is_absolute():
        return "absolute pattern"
    if _UNSAFE_PATTERN_CHARS & set(pattern):
        return "braces, brackets, ~ or backslashes are not allowed in patterns"
    for part in PurePosixPath(pattern).parts:
        if part == "..":
            return "parent traversal in a pattern"
        if part.startswith("."):
            return "dot-file or dot-folder segment in a pattern"
    return None


@dataclass(frozen=True)
class Sandbox:
    repo: Path
    tracked: frozenset[Path]
    search_roots: frozenset[Path]

    @classmethod
    def load(cls, repo: Path) -> Sandbox:
        """Build from git; raises SandboxError if a search root has a symlink or stray file."""
        root = repo.resolve()
        tracked = frozenset((root / name).resolve() for name in _git_lines(root, "ls-files"))
        for name in SEARCH_ROOTS:
            if any(path.is_symlink() for path in (root / name).rglob("*")):
                raise SandboxError(f"{name} contains a symlink")
            if _git_lines(root, "ls-files", "--others", "--exclude-standard", "--", name):
                raise SandboxError(f"{name} contains untracked files")
        return cls(root, tracked, frozenset(root / name for name in SEARCH_ROOTS))

    def _resolve(self, value: str) -> Path | None:
        if value.startswith("~"):
            return None
        path = Path(value)
        return (path if path.is_absolute() else self.repo / path).resolve()

    def read_refusal(self, file_path: object) -> str | None:
        if not isinstance(file_path, str) or not file_path:
            return "file_path is required"
        resolved = self._resolve(file_path)
        if resolved is None or resolved not in self.tracked:
            return "only git-tracked files may be read"
        return None

    def search_refusal(self, path: object, pattern: object) -> str | None:
        """Grep `path`+`glob` or Glob `path`+`pattern`: an allowed root and a safe pattern."""
        if not isinstance(path, str) or not path:
            return f"path is required and must be one of {', '.join(SEARCH_ROOTS)}"
        resolved = self._resolve(path)
        if resolved is None or not any(
            resolved == root or resolved.is_relative_to(root) for root in self.search_roots
        ):
            return f"search only inside {', '.join(SEARCH_ROOTS)}"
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
