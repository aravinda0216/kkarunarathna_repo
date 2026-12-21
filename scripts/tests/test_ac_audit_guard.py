"""Unit tests for scripts/ac_audit_guard.py (run: see scripts/README.md)."""

import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from ac_audit_guard import md_text, path_refusal, safe_verdict, tool_refusal

REPO = Path(__file__).resolve().parents[2]


@pytest.mark.parametrize(
    "value",
    [
        "backend/tests/acceptance/test_ac04_decision.py",
        str(REPO / "e2e" / "tests" / "stories" / "E9-S3.spec.ts"),
        "**/*.py",
        "backend/tests/**/test_ac*.py",
        ".",
    ],
)
def test_paths_inside_the_repo_are_allowed(value: str) -> None:
    assert path_refusal(value, REPO) is None


@pytest.mark.parametrize(
    ("value", "reason"),
    [
        ("~/.ssh/id_ed25519", "home-relative"),
        ("/etc/passwd", "outside"),
        ("../../secrets.txt", "outside"),
        ("backend/../../x", "outside"),
        ("/**/*.pem", "key or certificate"),
        ("/Users/**", "outside"),
        ("backend/.env", "secret"),
        (".env.local", "secret"),
        (".git/config", "secret"),
        ("deploy/server.key", "key or certificate"),
    ],
)
def test_paths_outside_the_repo_or_secret_are_refused(value: str, reason: str) -> None:
    refusal = path_refusal(value, REPO)
    assert refusal is not None and reason in refusal


def test_only_read_only_tools_run() -> None:
    assert tool_refusal("Bash", {"command": "env"}, REPO) is not None
    assert tool_refusal("Agent", {}, REPO) is not None
    assert tool_refusal("Read", {"file_path": "README.md"}, REPO) is None
    assert tool_refusal("Read", {"file_path": "/etc/hosts"}, REPO) is not None


def test_grep_regex_is_not_treated_as_a_path_but_its_glob_and_path_are() -> None:
    assert tool_refusal("Grep", {"pattern": "/etc/passwd|AC-04"}, REPO) is None
    assert tool_refusal("Grep", {"pattern": "x", "path": "/etc"}, REPO) is not None
    assert tool_refusal("Grep", {"pattern": "x", "glob": "../../**"}, REPO) is not None
    assert tool_refusal("Glob", {"pattern": "/home/**/*.py"}, REPO) is not None


def test_md_text_neutralises_markup_links_and_newlines() -> None:
    hostile = "ok\n## Heading ![x](javascript:alert(1)) <img src=x> `code` | col"
    out = md_text(hostile)
    assert "\n" not in out
    assert "javascript:" not in out
    assert "link removed" in out
    assert "<" not in out and ">" not in out
    assert re.search(r"(?<!\\)[|`!#\[\]*_]", out) is None, out


def test_md_text_caps_length_and_handles_empty() -> None:
    assert len(md_text("a" * 1000, limit=50)) <= 50
    assert md_text("   ") == "-"


@pytest.mark.parametrize(
    ("value", "expected"),
    [("COVERED", "COVERED"), ("PARTIAL", "PARTIAL"), ("<b>", "ERROR"), (None, "ERROR")],
)
def test_safe_verdict(value: object, expected: str) -> None:
    assert safe_verdict(value) == expected
