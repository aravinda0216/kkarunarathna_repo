"""The mypy commands in a CI workflow, and the paths each one type-checks (for quality_gate.py).

Only command text counts: step `name:` lines, YAML/shell comments and paths removed with
--exclude cannot make a command look as if it checks something it does not.
"""

import re

_MYPY = re.compile(r"(?:^|[\s\"'])mypy(?=\s|$)(?P<args>.*)$")
_COMMENT = re.compile(r"(?:^|\s)#.*$")
_TAKES_VALUE = frozenset(
    {
        "--exclude",
        "--config-file",
        "--python-version",
        "--python-executable",
        "--cache-dir",
        "--follow-imports",
        "--package",
        "-p",
        "--module",
        "-m",
    }
)


def mypy_calls(workflow_text: str) -> list[list[str]]:
    """Argument lists of every mypy command; step names and comments are ignored."""
    calls: list[list[str]] = []
    for line in workflow_text.splitlines():
        text = _COMMENT.sub("", line.strip().removeprefix("- ").strip())
        if text.startswith("name:"):
            continue
        match = _MYPY.search(text)
        if match:
            calls.append(match["args"].split())
    return calls


def _excluded(pattern: str, path: str) -> bool:
    """mypy matches --exclude against file paths, so try the folder with its slash as well."""
    try:
        return any(re.search(pattern, candidate) for candidate in (path, f"{path}/"))
    except re.error:
        return True  # an unreadable pattern could exclude anything: fail closed


def checked_paths(args: list[str]) -> set[str]:
    """Positional paths (trailing / dropped) minus any that an --exclude pattern matches."""
    paths: set[str] = set()
    excludes: list[str] = []
    expects_value: str | None = None
    for arg in args:
        option, _, value = arg.partition("=")
        if expects_value is not None:
            excludes += [arg] if expects_value == "--exclude" else []
            expects_value = None
        elif option in _TAKES_VALUE:
            if not value:
                expects_value = option
            elif option == "--exclude":
                excludes.append(value)
        elif not arg.startswith("-"):
            paths.add(arg.strip("\"'").rstrip("/"))
    return {path for path in paths if not any(_excluded(x, path) for x in excludes)}
