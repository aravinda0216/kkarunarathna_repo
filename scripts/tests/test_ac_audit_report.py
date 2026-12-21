"""Unit tests for scripts/ac_audit_report.py: escaping, verdict parsing and rendering."""

import re
from dataclasses import dataclass, field
from datetime import date

import pytest
from ac_audit_report import ERROR, MAX_CITED_TESTS, CitedTest, Verdict, md_text, render

UNESCAPED_MARKUP = re.compile(r"(?<!\\)[|`!#\[\]*_~@]")


@pytest.mark.parametrize(
    "hostile",
    [
        "ok\n## Heading ![x](javascript:alert(1)) <img src=x> `code` | col",
        "see www.evil.example/x now",
        "mail me@evil.example or mailto:a@b.example",
        "_https:" + "//evil.example/x",
        "reference [a][1]\n[1]: ftp:" + "//evil.example",
        "ping @someone and org/team",
    ],
)
def test_md_text_leaves_no_markup_links_or_newlines(hostile: str) -> None:
    out = md_text(hostile)
    assert "\n" not in out
    assert "evil" not in out
    assert "<" not in out
    assert ">" not in out
    assert UNESCAPED_MARKUP.search(out) is None, out


def test_md_text_drops_bidi_and_zero_width_characters() -> None:
    assert md_text("abc\u202edef\u200bghi") == "abcdefghi"


@pytest.mark.parametrize("text", ["<" * 100, "|" * 100, "a" * 1000, "&" * 80])
def test_md_text_output_is_capped(text: str) -> None:
    assert len(md_text(text, limit=50)) <= 50


def test_md_text_never_cuts_an_escape_in_half() -> None:
    out = md_text("a" + "|" * 40, limit=10)
    assert not out.rstrip("…").endswith("\\")


def test_md_text_empty_is_a_dash() -> None:
    assert md_text("   ") == "-"


def test_verdict_from_well_formed_output() -> None:
    output = {
        "verdict": "PARTIAL",
        "gaps": "g",
        "tests": [{"location": "a::b", "verifies": "v"}],
    }
    verdict = Verdict.from_output(output, 0.01)
    assert verdict == Verdict("PARTIAL", (CitedTest("a::b", "v"),), "g", 0.01)


@pytest.mark.parametrize(
    "output",
    [None, "COVERED", {"verdict": "NOT RUN"}, {"verdict": "<b>"}, {"verdict": None}],
)
def test_off_schema_output_is_an_error(output: object) -> None:
    assert Verdict.from_output(output, None).verdict == ERROR


def test_odd_tests_field_is_ignored() -> None:
    assert Verdict.from_output({"verdict": "MISSING", "tests": "abc"}, None).tests == ()


@dataclass
class _Criterion:
    text: str
    specs: list[str] = field(default_factory=list)
    tagged: list[str] = field(default_factory=list)


def test_render_escapes_every_model_field_and_marks_not_run() -> None:
    criteria = {
        "AC-04": _Criterion("Given **x**", ["underwriting_spec.md"], ["a/test_b.py"]),
        "AC-05": _Criterion("Given y"),
    }
    hostile = Verdict(
        "COVERED",
        (CitedTest("a`|b", "<img src=x onerror=1>"),),
        "x\n# H ![i](javascript:alert(1))",
        0.01,
    )
    out = render(criteria, {"AC-04": hostile}, "m", ("Read",), date(2026, 12, 21))
    assert "Generated 2026-12-21" in out
    assert "| AC-05 | NOT RUN |" in out
    assert "<img" not in out
    assert "javascript:" not in out
    assert "a\\`\\|b: &lt;img src=x onerror=1&gt;" in out
    assert "Audit cost: $0.0100" in out


def test_cited_tests_are_capped() -> None:
    many = [{"location": f"t{n}", "verifies": "x"} for n in range(MAX_CITED_TESTS + 5)]
    verdict = Verdict.from_output({"verdict": "COVERED", "tests": many, "gaps": ""}, None)
    assert len(verdict.tests) == MAX_CITED_TESTS
    tests_schema = Verdict.json_schema()["properties"]["tests"]  # type: ignore[index]
    assert tests_schema["maxItems"] == MAX_CITED_TESTS
