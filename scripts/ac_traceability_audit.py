"""AC traceability audit with the Claude Agent SDK.

Reads the acceptance criteria (AC-NN) from specs/*_spec.md, finds the tests tagged with each
one (pytest `ac("AC-NN")` marker, Playwright `@AC-NN` title tag), then asks Claude, through
`claude_agent_sdk.query()` with read-only tools, whether those tests really verify the
criterion. Writes specs/reviews/ac-traceability.md.

    pip install -r scripts/requirements.txt
    export ANTHROPIC_API_KEY=...            # or a logged-in Claude Code CLI
    python scripts/ac_traceability_audit.py                 # all ACs
    python scripts/ac_traceability_audit.py --only AC-04    # one AC
    python scripts/ac_traceability_audit.py --dry-run       # tag scan only, no Claude call

The agent may only Read, Grep and Glob inside the repository (no Bash, Write or Edit), and
filesystem settings and hooks are not loaded (setting_sources=[]).
"""

from __future__ import annotations

import argparse
import asyncio
import json
import re
import sys
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[1]
SPECS = REPO / "specs"
REPORT = SPECS / "reviews" / "ac-traceability.md"
READ_ONLY_TOOLS = ["Read", "Grep", "Glob"]
AC_ROW = re.compile(r"^\|\s*(AC-\d{2})\s*\|\s*(.+?)\s*\|", re.MULTILINE)
AC_ID = re.compile(r"\bAC-\d{2}\b")
PYTEST_TAG = re.compile(r"""pytest\.mark\.ac\(\s*["'](AC-\d{2})["']\s*\)""")
PLAYWRIGHT_TAG = re.compile(r"@(AC-\d{2})\b")

VERDICT_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "verdict": {"type": "string", "enum": ["COVERED", "PARTIAL", "MISSING"]},
        "tests": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "location": {"type": "string", "description": "path::test name"},
                    "verifies": {"type": "string", "description": "what it asserts, one line"},
                },
                "required": ["location", "verifies"],
            },
        },
        "gaps": {"type": "string", "description": "parts of the criterion no test checks"},
    },
    "required": ["verdict", "tests", "gaps"],
}

PROMPT = """You audit requirement-to-test traceability for this repository (read-only).

Acceptance criterion {ac}: {criterion}
Feature specs that mention it: {specs}
Tests tagged {ac} (found by a tag scan): {tagged}

1. Read each tagged test. Also search for other tests that verify this criterion
   (backend/tests, e2e/tests) even if untagged.
2. Judge, part by part (each Given / When / Then clause), whether the assertions verify it.
   A test that only exercises the code without asserting the Then does not count.
3. Verdict: COVERED (every Then clause asserted), PARTIAL (some), MISSING (none).
Cite only files and test names you have actually opened. Answer in the JSON schema."""


@dataclass
class Criterion:
    ac: str
    text: str
    specs: list[str] = field(default_factory=list)
    tagged: list[str] = field(default_factory=list)


def load_criteria(specs_dir: Path = SPECS) -> dict[str, Criterion]:
    """AC-NN -> criterion text (from the app_spec table) and every spec file naming it."""
    criteria: dict[str, Criterion] = {}
    for ac, text in AC_ROW.findall((specs_dir / "app_spec.md").read_text(encoding="utf-8")):
        criteria[ac] = Criterion(ac, re.sub(r"\*\*", "", text))
    for spec in sorted(specs_dir.glob("*_spec.md")):
        for ac in sorted(set(AC_ID.findall(spec.read_text(encoding="utf-8")))):
            if ac in criteria and spec.name != "app_spec.md":
                criteria[ac].specs.append(spec.name)
    return criteria


def scan_tags(criteria: dict[str, Criterion], repo: Path = REPO) -> None:
    """Fill `tagged` with the files carrying each AC's pytest marker or Playwright tag."""
    backend_tests = (repo / "backend" / "tests").rglob("test_*.py")
    # tests/architecture holds the tag checker itself, whose fixtures contain sample tags.
    sources = [(p, PYTEST_TAG) for p in backend_tests if "architecture" not in p.parts]
    sources += [(p, PLAYWRIGHT_TAG) for p in (repo / "e2e" / "tests").rglob("*.spec.ts")]
    for path, pattern in sorted(sources):
        for ac in sorted(set(pattern.findall(path.read_text(encoding="utf-8")))):
            if ac in criteria:
                criteria[ac].tagged.append(str(path.relative_to(repo)))


async def judge(criterion: Criterion, model: str | None, budget: float) -> dict[str, Any]:
    """Ask Claude (read-only) to judge the tests for one criterion; returns the JSON verdict."""
    from claude_agent_sdk import ClaudeAgentOptions, ResultMessage, query

    options = ClaudeAgentOptions(
        cwd=str(REPO),
        tools=READ_ONLY_TOOLS,
        allowed_tools=READ_ONLY_TOOLS,
        disallowed_tools=["Bash", "Write", "Edit", "NotebookEdit", "WebFetch", "WebSearch"],
        setting_sources=[],
        max_turns=25,
        max_budget_usd=budget,
        model=model,
        output_format={"type": "json_schema", "schema": VERDICT_SCHEMA},
    )
    prompt = PROMPT.format(
        ac=criterion.ac,
        criterion=criterion.text,
        specs=", ".join(criterion.specs) or "none",
        tagged=", ".join(criterion.tagged) or "none",
    )
    async for message in query(prompt=prompt, options=options):
        if isinstance(message, ResultMessage):
            if message.is_error or not isinstance(message.structured_output, dict):
                detail = message.errors or message.result or message.subtype
                return {"verdict": "ERROR", "tests": [], "gaps": f"audit failed: {detail}"}
            result: dict[str, Any] = message.structured_output
            result["cost_usd"] = message.total_cost_usd
            return result
    return {"verdict": "ERROR", "tests": [], "gaps": "no result message"}


def render(criteria: dict[str, Criterion], verdicts: dict[str, dict[str, Any]], model: str) -> str:
    lines = [
        "# AC traceability audit",
        "",
        (
            f"Generated {date.today().isoformat()} by `scripts/ac_traceability_audit.py` "
            f"(Claude Agent SDK, model: {model}, tools: {', '.join(READ_ONLY_TOOLS)})."
        ),
        "Tagged tests come from a deterministic tag scan; verdicts and notes are Claude's reading",
        "of those tests and must be checked by a person before they are relied on.",
        "",
        "| AC | Verdict | Tagged test files | Gaps |",
        "|----|---------|-------------------|------|",
    ]
    for ac, criterion in criteria.items():
        verdict = verdicts.get(ac, {"verdict": "NOT RUN", "gaps": ""})
        tagged = "<br>".join(f"`{t}`" for t in criterion.tagged) or "none"
        gaps = str(verdict.get("gaps", "")).replace("|", "\\|").replace("\n", " ")
        lines.append(f"| {ac} | {verdict['verdict']} | {tagged} | {gaps or '-'} |")
    for ac, criterion in criteria.items():
        lines += ["", f"## {ac}", "", f"> {criterion.text}", ""]
        lines.append(f"Specs: {', '.join(criterion.specs) or 'none'}")
        if ac not in verdicts:
            continue
        verdict = verdicts[ac]
        lines.append("")
        for test in verdict.get("tests", []):
            lines.append(f"- `{test['location']}`: {test['verifies']}")
        if verdict.get("cost_usd") is not None:
            lines += ["", f"Audit cost: ${verdict['cost_usd']:.4f}"]
    return "\n".join(lines) + "\n"


async def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--only", action="append", help="audit only this AC (repeatable)")
    parser.add_argument("--model", default=None, help="model id (default: the CLI default)")
    parser.add_argument("--budget", type=float, default=1.0, help="max USD per AC")
    parser.add_argument("--dry-run", action="store_true", help="tag scan only, print JSON")
    args = parser.parse_args(argv)

    criteria = load_criteria()
    scan_tags(criteria)
    if args.only:
        criteria = {ac: c for ac, c in criteria.items() if ac in set(args.only)}
    if args.dry_run:
        print(json.dumps({ac: c.__dict__ for ac, c in criteria.items()}, indent=2))
        return 0

    verdicts = {}
    for ac, criterion in criteria.items():
        print(f"auditing {ac} ...", file=sys.stderr)
        verdicts[ac] = await judge(criterion, args.model, args.budget)
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text(render(criteria, verdicts, args.model or "CLI default"), encoding="utf-8")
    print(f"wrote {REPORT.relative_to(REPO)}", file=sys.stderr)
    return 1 if any(v["verdict"] == "ERROR" for v in verdicts.values()) else 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main(sys.argv[1:])))
