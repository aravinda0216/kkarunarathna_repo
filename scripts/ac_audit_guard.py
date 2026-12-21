"""Allowlist sandbox for the AC audit agent (used by ac_traceability_audit.py).

The repository is public and the sandbox only starts on a clean working tree, so a file
git tracks holds nothing that is not already public. The agent may:
- Read a git-tracked regular file (no symlinks or submodules; the path is resolved);
- Grep or Glob with an explicit path that is a tracked file or a directory holding tracked
  files under SEARCH_ROOTS, and a plain relative pattern (no `..`, absolute paths, braces,
  brackets, `~`, backslashes or dot-segments).
- call StructuredOutput, the CLI's built-in tool that returns the --json-schema answer.
`Sandbox.load` refuses to start when tracked files have uncommitted changes or hidden-change
index flags, or when a search root holds a symlink, an untracked file, or an ignored file
other than build noise (`is_build_noise`).
Everything else, including any other tool, is refused. Unit-tested in
scripts/tests/test_ac_audit_guard.py.
"""

from __future__ import annotations

import subprocess
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

READ_ONLY_TOOLS = ("Read", "Grep", "Glob")
# The CLI returns --json-schema output by calling this built-in tool. It touches no files:
# its input is the answer itself, which Verdict.from_output validates.
OUTPUT_TOOL = "StructuredOutput"
SEARCH_ROOTS = ("backend/src", "backend/tests", "e2e/tests", "specs")
VISUAL_TESTS = PurePosixPath("e2e/tests/visual")
_UNSAFE_PATTERN_CHARS = frozenset("{}[]~\\")
_REGULAR_FILE_MODES = frozenset({"100644", "100755"})  # no symlinks (120000), no gitlinks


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


def is_build_noise(ignored: str) -> bool:
    """An ignored file the sandbox tolerates in a search root, judged by its place, not its
    name alone: bytecode in __pycache__, a .DS_Store, or a local (non-Linux) Playwright render
    in a visual-snapshot folder (.gitignore keeps only the Linux baselines)."""
    path = PurePosixPath(ignored)
    if path.parent.name == "__pycache__" and path.suffix == ".pyc":
        return True
    if path.name == ".DS_Store":
        return True
    return (
        path.parent.parent == VISUAL_TESTS
        and path.parent.name.endswith("-snapshots")
        and path.name.endswith(("-darwin.png", "-win32.png"))
    )


def _tracked_regular_files(root: Path) -> frozenset[Path]:
    """Tracked regular files only (`ls-files -s` mode 100644/100755)."""
    files: set[Path] = set()
    for entry in _git(root, "ls-files", "-s"):
        meta, name = entry.split("\t", 1)
        if meta.split()[0] in _REGULAR_FILE_MODES:
            files.add(root / name)
    return frozenset(files)


def _searchable(tracked: Iterable[Path], roots: Iterable[Path]) -> frozenset[Path]:
    """Tracked files under the roots and every folder above them, up to the root."""
    root_list = list(roots)
    return frozenset(
        candidate
        for path in tracked
        for candidate in (path, *path.parents)
        if any(candidate.is_relative_to(r) for r in root_list)
    )


def _check_tree(root: Path) -> None:
    """A clean index and worktree: no uncommitted changes and no hidden-change index flags."""
    if _git(root, "status", "--porcelain", "--untracked-files=no"):
        raise SandboxError("tracked files have uncommitted changes; commit or stash first")
    flagged = [e for e in _git(root, "ls-files", "-v") if e[0].islower() or e[0] == "S"]
    if flagged:
        raise SandboxError("files are marked assume-unchanged or skip-worktree")


def _check_root(root: Path, name: str) -> None:
    if any(path.is_symlink() for path in (root / name).rglob("*")):
        raise SandboxError(f"{name} contains a symlink")
    if _git(root, "ls-files", "--others", "--exclude-standard", "--", name):
        raise SandboxError(f"{name} contains untracked files")
    for ignored in _git(
        root, "ls-files", "--others", "--ignored", "--exclude-standard", "--", name
    ):
        if not is_build_noise(ignored):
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
        _check_tree(root)
        for name in SEARCH_ROOTS:
            _check_root(root, name)
        tracked = _tracked_regular_files(root)
        searchable = _searchable(tracked, (root / name for name in SEARCH_ROOTS))
        return cls(root, tracked, searchable)

    def _resolve(self, value: str) -> Path | None:
        if value.startswith("~"):
            return None
        try:
            path = Path(value)
            return (path if path.is_absolute() else self.repo / path).resolve()
        # e.g. an embedded NUL; any other exception is denied by the hook in make_guard
        except (OSError, ValueError):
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
        if tool == OUTPUT_TOOL:
            return None
        return f"{tool} is not allowed (read-only tools: {', '.join(READ_ONLY_TOOLS)})"
