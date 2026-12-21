"""Verdict model and Markdown report for the AC traceability audit.

Every model-written string reaches the report through `md_text`: one line, control and
format characters (bidi, zero-width) dropped, links / www / e-mail addresses removed,
`&<>` as HTML entities, Markdown characters and `@` backslash-escaped, then capped to
`limit` characters of output. Unit-tested in scripts/tests/test_ac_audit_report.py.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from typing import Literal, Protocol, get_args

ModelVerdict = Literal["COVERED", "PARTIAL", "MISSING"]
VerdictName = Literal["COVERED", "PARTIAL", "MISSING", "ERROR"]
MODEL_VERDICTS: tuple[ModelVerdict, ...] = get_args(ModelVerdict)
ERROR: VerdictName = "ERROR"
NOT_RUN = "NOT RUN"  # shown for an AC the run did not reach; never a Verdict value
_LINK = re.compile(
    r"(?:https?|ftp|file|data|javascript|mailto|xmpp|vbscript):\S*"
    r"|www\.\S+"
    r"|[\w.+-]+@[\w-]+(?:\.[\w-]+)+",
    re.IGNORECASE,
)
_ENTITIES = {"&": "&amp;", "<": "&lt;", ">": "&gt;"}
_BACKSLASHED = frozenset("\\`*_[]!|#~@")


def md_text(value: object, limit: int = 300) -> str:
    """Inert one-line Markdown text of at most `limit` characters ("-" when empty)."""
    kept = "".join(c for c in str(value) if unicodedata.category(c) not in {"Cc", "Cf"})
    text = _LINK.sub(" link removed ", " ".join(kept.split()))
    text = " ".join(text.split())
    out: list[str] = []
    size = 0
    for char in text:
        token = _ENTITIES.get(char) or ("\\" + char if char in _BACKSLASHED else char)
        if size + len(token) > limit - 1:
            out.append("…")
            break
        out.append(token)
        size += len(token)
    return "".join(out) or "-"


MAX_CITED_TESTS = 20  # bounds report length; each field is capped by md_text


@dataclass(frozen=True)
class CitedTest:
    location: str
    verifies: str


def _narrow(value: object) -> VerdictName:
    for name in MODEL_VERDICTS:
        if value == name:
            return name
    return ERROR


@dataclass(frozen=True)
class Verdict:
    """One AC's audit result. cost_usd is the SDK's float USD figure (reporting only, never
    used in lending arithmetic, so the project's Decimal-money rule does not apply)."""

    verdict: VerdictName
    tests: tuple[CitedTest, ...]
    gaps: str
    cost_usd: float | None = None

    @classmethod
    def from_output(cls, output: object, cost_usd: float | None) -> Verdict:
        """Parse the model's structured output; anything off-schema becomes an ERROR verdict."""
        if not isinstance(output, Mapping):
            return cls.failed("structured output is not an object", cost_usd)
        raw_tests = output.get("tests")
        tests = tuple(
            CitedTest(str(item.get("location", "")), str(item.get("verifies", "")))
            for item in (raw_tests if isinstance(raw_tests, Sequence) else ())
            if isinstance(item, Mapping)
        )[:MAX_CITED_TESTS]
        return cls(_narrow(output.get("verdict")), tests, str(output.get("gaps", "")), cost_usd)

    @staticmethod
    def json_schema() -> dict[str, object]:
        """The structured-output schema `from_output` parses."""
        test = {
            "type": "object",
            "properties": {
                "location": {"type": "string", "description": "path::test name"},
                "verifies": {"type": "string", "description": "what it asserts, one line"},
            },
            "required": ["location", "verifies"],
            "additionalProperties": False,
        }
        return {
            "type": "object",
            "properties": {
                "verdict": {"type": "string", "enum": list(MODEL_VERDICTS)},
                "tests": {"type": "array", "items": test, "maxItems": MAX_CITED_TESTS},
                "gaps": {"type": "string", "description": "parts of the criterion no test checks"},
            },
            "required": ["verdict", "tests", "gaps"],
            "additionalProperties": False,
        }

    @classmethod
    def failed(cls, detail: object, cost_usd: float | None = None) -> Verdict:
        return cls(ERROR, (), f"audit failed: {detail}", cost_usd)


class CriterionView(Protocol):
    @property
    def text(self) -> str: ...
    @property
    def specs(self) -> Sequence[str]: ...
    @property
    def tagged(self) -> Sequence[str]: ...


def _summary_row(ac: str, criterion: CriterionView, verdict: Verdict | None) -> str:
    tagged = "<br>".join(md_text(path) for path in criterion.tagged) or "none"
    if verdict is None:
        return f"| {ac} | {NOT_RUN} | {tagged} | - |"
    return f"| {ac} | {verdict.verdict} | {tagged} | {md_text(verdict.gaps)} |"


def _details(ac: str, criterion: CriterionView, verdict: Verdict | None) -> list[str]:
    lines = ["", f"## {ac}", "", f"> {md_text(criterion.text, 600)}", ""]
    lines.append(f"Specs: {md_text(', '.join(criterion.specs) or 'none')}")
    if verdict is None:
        return lines
    lines.append("")
    lines += [f"- {md_text(t.location)}: {md_text(t.verifies)}" for t in verdict.tests]
    if verdict.cost_usd is not None:
        lines += ["", f"Audit cost: ${verdict.cost_usd:.4f}"]
    return lines


def render(
    criteria: Mapping[str, CriterionView],
    verdicts: Mapping[str, Verdict],
    model: str,
    tools: Sequence[str],
    generated: date,
) -> str:
    """The Markdown report."""
    lines = [
        "# AC traceability audit",
        "",
        (
            f"Generated {generated.isoformat()} by `scripts/ac_traceability_audit.py` "
            f"(Claude Agent SDK, model: {md_text(model)}, tools: {', '.join(tools)})."
        ),
        "Tagged tests come from a deterministic tag scan; verdicts and notes are Claude's reading",
        "of those tests and must be checked by a person before they are relied on.",
        "",
        "| AC | Verdict | Tagged test files | Gaps |",
        "|----|---------|-------------------|------|",
    ]
    lines += [_summary_row(ac, c, verdicts.get(ac)) for ac, c in criteria.items()]
    for ac, criterion in criteria.items():
        lines += _details(ac, criterion, verdicts.get(ac))
    return "\n".join(lines) + "\n"
