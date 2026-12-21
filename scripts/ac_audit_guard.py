"""Safety helpers for ac_traceability_audit.py: a repository-only tool guard and Markdown
escaping for model-written text. Pure functions, no SDK import, unit-tested in
scripts/tests/test_ac_audit_guard.py."""

from __future__ import annotations

import re
from pathlib import Path, PurePath
from typing import Any

READ_ONLY_TOOLS = ("Read", "Grep", "Glob")
VERDICTS = frozenset({"COVERED", "PARTIAL", "MISSING", "ERROR", "NOT RUN"})
# Which input fields of each tool name a file or directory (Grep's `pattern` is a regex).
PATH_FIELDS = {
    "Read": ("file_path",),
    "Grep": ("path", "glob"),
    "Glob": ("path", "pattern"),
}
SENSITIVE_NAMES = re.compile(r"^(\.env.*|\.git|\.ssh|\.aws|\.claude|id_[a-z0-9]+)$", re.IGNORECASE)
SENSITIVE_SUFFIXES = (".pem", ".key", ".p12", ".pfx", ".jks")
_GLOB_CHARS = re.compile(r"[*?\[{]")
_URL = re.compile(r"\b(?:https?|ftp|file|data|javascript):\S*", re.IGNORECASE)
_MD_SPECIAL = re.compile(r"([\\`*_\[\]!|#~])")


def _literal_prefix(value: str) -> str:
    """The part of a glob before its first wildcard (the directory it can reach)."""
    match = _GLOB_CHARS.search(value)
    return value if match is None else value[: match.start()]


def path_refusal(value: str, repo: Path) -> str | None:
    """Why `value` may not be touched, or None when it stays inside `repo` and is not secret."""
    if value.startswith("~"):
        return "home-relative paths are outside the repository"
    raw = PurePath(value)
    if any(SENSITIVE_NAMES.match(part) for part in raw.parts):
        return "secret or VCS path"
    if any(part.lower().endswith(SENSITIVE_SUFFIXES) for part in raw.parts):
        return "key or certificate file"
    prefix = _literal_prefix(value) or "."
    resolved = (
        (repo / prefix).resolve() if not Path(prefix).is_absolute() else Path(prefix).resolve()
    )
    if not resolved.is_relative_to(repo.resolve()):
        return "outside the repository"
    return None


def tool_refusal(tool: str, tool_input: dict[str, Any], repo: Path) -> str | None:
    """Why this tool call is refused, or None to let it run."""
    if tool not in READ_ONLY_TOOLS:
        return f"{tool} is not one of the read-only tools {', '.join(READ_ONLY_TOOLS)}"
    for name in PATH_FIELDS[tool]:
        value = tool_input.get(name)
        if isinstance(value, str) and value:
            reason = path_refusal(value, repo)
            if reason:
                return f"{name}={value!r}: {reason}"
    return None


def md_text(value: object, limit: int = 300) -> str:
    """One-line, length-capped Markdown text with URLs removed and markup characters escaped."""
    text = " ".join(str(value).split())
    text = _URL.sub("[link removed]", text)
    if len(text) > limit:
        text = text[: limit - 1] + "…"
    text = text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    return _MD_SPECIAL.sub(r"\\\1", text) or "-"


def safe_verdict(value: object) -> str:
    """The verdict if it is one of the known values, else ERROR."""
    return value if isinstance(value, str) and value in VERDICTS else "ERROR"
