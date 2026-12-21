#!/usr/bin/env python3
"""CI quality gate (E11-S3 AC6, NFR-13). Exits 1 and prints every violation found.

Checks: backend and frontend line coverage >= 80%, mypy --strict over src and tests (workflow
and pyproject), tsconfig with "strict": true, no function over 50 lines, no file over 300.
All inputs are paths so tests can aim the gate at temporary fixture trees. The numeric limits
can be tightened but never relaxed: a looser value is itself a violation.
"""

import argparse
import ast
import json
import re
import sys
import tomllib
import xml.etree.ElementTree as ET
from collections.abc import Callable, Sequence
from pathlib import Path

from mypy_gate import config_problems, workflow_problem  # sibling module (scripts/ci/)

MIN_COVERAGE = 80.0
MAX_FUNCTION_LINES = 50
MAX_FILE_LINES = 300
_CONTROL = {"if", "for", "while", "switch", "catch", "with", "else", "return", "await", "do"}
_ARROW = re.compile(r"=>\s*$")
_FUNCTION_KEYWORD = re.compile(r"\bfunction\b[^()]*\([^{}]*\)\s*(:\s*[^{};]+)?$", re.S)
_METHOD = re.compile(
    r"^(?:(?:public|private|protected|static|async|get|set|override|readonly|abstract)\s+)*"
    r"\*?(?P<name>[#\w$]+)\s*(?:<[^()]*>)?\s*\([^{}]*\)\s*(?::\s*[^{};=]+)?$",
    re.S,
)


# ---------------------------------------------------------------- coverage
def backend_coverage(path: Path) -> float:
    """Line coverage percent from a Cobertura coverage.xml."""
    root = ET.parse(path).getroot()  # noqa: S314  (trusted CI artefact)
    valid, covered = root.get("lines-valid"), root.get("lines-covered")
    if valid and covered and int(valid) > 0:
        return 100.0 * int(covered) / int(valid)
    return 100.0 * float(root.get("line-rate", "0"))


def frontend_coverage(path: Path) -> float:
    """Line coverage percent from a coverage-summary.json (`total.lines.pct`)."""
    data = json.loads(path.read_text(encoding="utf-8"))
    return float(data["total"]["lines"]["pct"])


def check_coverage(
    label: str, path: Path, reader: Callable[[Path], float], minimum: float
) -> list[str]:
    if not path.is_file():
        return [f"{label} coverage report not found: {path}"]
    try:
        percent = reader(path)
    except (ET.ParseError, KeyError, ValueError, TypeError, OSError) as error:
        return [f"{label} coverage report unreadable ({path}): {error!r}"]
    if percent < minimum:
        return [f"{label} line coverage {percent:.2f}% is below {minimum:g}%"]
    return []


# ------------------------------------------------------------------ strict
def check_mypy_strict(pyproject: Path, workflow: Path | None) -> list[str]:
    """pyproject is strict and narrows nothing; CI runs the exact backend mypy command."""
    try:
        config = tomllib.loads(pyproject.read_text(encoding="utf-8"))
        text = workflow.read_text(encoding="utf-8") if workflow is not None else None
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError) as error:
        return [f"cannot read {pyproject} or {workflow}: {error!r}"]
    found = [f"{pyproject}: {problem}" for problem in config_problems(config)]
    if config.get("tool", {}).get("mypy", {}).get("strict") is not True:
        found.append(f"{pyproject}: [tool.mypy] strict is not true")
    if text is not None:
        problem = workflow_problem(text)
        found += [f"{workflow}: {problem}"] if problem else []
        found += [
            f"{workflow}: mypy is not run with --strict: {line.strip()}"
            for line in text.splitlines()
            if re.search(r"(^|[\s\"'])mypy\s", line + " ")
            and not line.lstrip().startswith("#")
            and "--strict" not in line
        ]
    return found


def _strip_jsonc(text: str) -> str:
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    text = re.sub(r"(?m)^\s*//.*$", "", text)
    return re.sub(r",(\s*[}\]])", r"\1", text)


def check_tsconfig_strict(directory: Path) -> list[str]:
    """tsconfig.json has compilerOptions.strict true; no tsconfig*.json switches it off."""
    configs = sorted(directory.glob("tsconfig*.json"))
    if not (directory / "tsconfig.json").is_file():
        return [f"{directory}: tsconfig.json not found"]
    found: list[str] = []
    for config in configs:
        try:
            options = json.loads(_strip_jsonc(config.read_text(encoding="utf-8")))
        except (OSError, json.JSONDecodeError) as error:
            found.append(f"{config}: unreadable ({error!r})")
            continue
        strict = options.get("compilerOptions", {}).get("strict")
        if strict is False or (config.name == "tsconfig.json" and strict is not True):
            found.append(f'{config}: "strict": true is required (found {strict!r})')
    return found


# ----------------------------------------------------------------- lengths
def python_functions(path: Path) -> list[tuple[str, int, int]]:
    """(name, first line, line count) of every function and method in a Python file."""
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    return [
        (node.name, node.lineno, (node.end_lineno or node.lineno) - node.lineno + 1)
        for node in ast.walk(tree)
        if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef)
    ]


def mask_ts(text: str) -> str:
    """Blank out comments, strings, template literals and regex literals, keeping newlines."""
    out: list[str] = []
    i, n, prev = 0, len(text), ""
    while i < n:
        ch, nxt = text[i], text[i + 1 : i + 2]
        end = -1
        if ch == "/" and nxt == "/":
            end = text.find("\n", i)
            end = n if end < 0 else end
        elif ch == "/" and nxt == "*":
            end = text.find("*/", i + 2)
            end = n if end < 0 else end + 2
        elif ch in "\"'`":
            end = _string_end(text, i)
        elif ch == "/" and (prev == "" or prev in "(,=:[!&|?{};"):
            end = _regex_end(text, i)
        if end > i:
            out.append("".join("\n" if c == "\n" else " " for c in text[i:end]))
            i = end
            continue
        out.append(ch)
        if not ch.isspace():
            prev = ch
        i += 1
    return "".join(out)


def _string_end(text: str, start: int) -> int:
    quote, i = text[start], start + 1
    while i < len(text):
        if text[i] == "\\":
            i += 2
            continue
        if text[i] == quote or (text[i] == "\n" and quote != "`"):
            return i + 1
        i += 1
    return len(text)


def _regex_end(text: str, start: int) -> int:
    i, in_class = start + 1, False
    while i < len(text) and text[i] != "\n":
        if text[i] == "\\":
            i += 2
            continue
        in_class = in_class if text[i] not in "[]" else text[i] == "["
        if text[i] == "/" and not in_class:
            return i + 1
        i += 1
    return -1


def _function_name(header: str) -> str | None:
    """Name of the function a block header opens, or None when it opens something else."""
    header = header.strip()
    if not header:
        return None
    if _ARROW.search(header):
        named = re.search(r"(?:const|let|var)\s+([\w$]+)|([\w$]+)\s*[:=]\s*[^=]*$", header)
        return (named.group(1) or named.group(2)) if named else "<arrow>"
    declared = re.search(r"\bfunction\s*\*?\s*([\w$]*)", header)
    if declared and _FUNCTION_KEYWORD.search(header):
        return declared.group(1) or "<anonymous>"
    method = _METHOD.match(header)
    if method and method.group("name") not in _CONTROL and not header.startswith("else"):
        return method.group("name")
    return None


def ts_functions(text: str) -> list[tuple[str, int, int]]:
    """(name, first line, line count) of functions, methods and arrow functions (heuristic)."""
    masked = mask_ts(text)
    stack: list[tuple[str | None, int]] = []
    found: list[tuple[str, int, int]] = []
    boundary = 0
    for i, ch in enumerate(masked):
        if ch == "{":
            header = masked[boundary:i]
            lead = len(header) - len(header.lstrip())
            line = masked.count("\n", 0, boundary + lead) + 1
            stack.append((_function_name(header), line))
            boundary = i + 1
        elif ch == "}":
            if stack:
                name, line = stack.pop()
                if name is not None:
                    found.append((name, line, masked.count("\n", 0, i) + 1 - line + 1))
            boundary = i + 1
        elif ch == ";":
            boundary = i + 1
    return found


def check_lengths(
    root: Path, suffix: str, max_function: int, max_file: int, *, label: str
) -> list[str]:
    """Violations for every non-test source file under `root` with the given suffix."""
    found: list[str] = []
    if not root.is_dir():
        return [f"{label} source directory not found: {root}"]
    for path in sorted(root.rglob(f"*{suffix}")):
        if path.name.endswith((".spec.ts", ".d.ts")) or "node_modules" in path.parts:
            continue
        text = path.read_text(encoding="utf-8")
        lines = len(text.splitlines())
        if lines > max_file:
            found.append(f"{path}: file has {lines} lines (limit {max_file})")
        scan = python_functions if suffix == ".py" else lambda p: ts_functions(p.read_text("utf-8"))
        for name, first, count in scan(path):
            if count > max_function:
                found.append(
                    f"{path}:{first}: function {name} has {count} lines (limit {max_function})"
                )
    return found


# -------------------------------------------------------------------- main
def parse_args(argv: Sequence[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--backend-cov", type=Path, default=Path("backend/coverage.xml"))
    parser.add_argument(
        "--frontend-cov", type=Path, default=Path("frontend/coverage/coverage-summary.json")
    )
    parser.add_argument("--pyproject", type=Path, default=Path("backend/pyproject.toml"))
    parser.add_argument("--workflow", type=Path, default=Path(".github/workflows/ci.yml"))
    parser.add_argument("--tsconfig-dir", type=Path, default=Path("frontend"))
    parser.add_argument("--backend-src", type=Path, default=Path("backend/src"))
    parser.add_argument("--frontend-src", type=Path, default=Path("frontend/src"))
    parser.add_argument("--min-coverage", type=float, default=MIN_COVERAGE)
    parser.add_argument("--max-function-lines", type=int, default=MAX_FUNCTION_LINES)
    parser.add_argument("--max-file-lines", type=int, default=MAX_FILE_LINES)
    return parser.parse_args(argv)


def threshold_violations(args: argparse.Namespace) -> list[str]:
    found: list[str] = []
    if args.min_coverage < MIN_COVERAGE:
        found.append(f"--min-coverage {args.min_coverage:g} is below the {MIN_COVERAGE:g} floor")
    if args.max_function_lines > MAX_FUNCTION_LINES:
        found.append(f"--max-function-lines {args.max_function_lines} exceeds {MAX_FUNCTION_LINES}")
    if args.max_file_lines > MAX_FILE_LINES:
        found.append(f"--max-file-lines {args.max_file_lines} exceeds {MAX_FILE_LINES}")
    return found


def run(args: argparse.Namespace) -> list[str]:
    workflow = args.workflow if args.workflow.is_file() else None
    found = threshold_violations(args)
    found += check_coverage("backend", args.backend_cov, backend_coverage, args.min_coverage)
    found += check_coverage("frontend", args.frontend_cov, frontend_coverage, args.min_coverage)
    found += check_mypy_strict(args.pyproject, workflow)
    if workflow is None:
        found.append(f"workflow not found: {args.workflow}")
    found += check_tsconfig_strict(args.tsconfig_dir)
    for root, suffix, label in (
        (args.backend_src, ".py", "backend"),
        (args.frontend_src, ".ts", "frontend"),
    ):
        found += check_lengths(
            root, suffix, args.max_function_lines, args.max_file_lines, label=label
        )
    return found


def main(argv: Sequence[str] | None = None) -> int:
    violations = run(parse_args(argv))
    for violation in violations:
        print(f"QUALITY GATE FAIL: {violation}")
    if violations:
        return 1
    print("quality gate passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
