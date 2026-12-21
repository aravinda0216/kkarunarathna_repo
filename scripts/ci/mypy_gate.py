"""NFR-13 mypy rules for quality_gate.py: what CI must run and what pyproject must not do.

ci.yml is trusted and committed, so instead of parsing arbitrary shell the gate requires one
exact command in a job that runs in backend/ with no `if:` and no `continue-on-error`.
Anything else (other paths, extra options, comments, `|| true`, `$VARS`, line continuations,
`echo`, `cd`) is not that command, so the gate fails closed. Every job is read as text
under the top-level `jobs:` key; jobs are the two-space-indented keys.
"""

import re
from collections.abc import Mapping

REQUIRED_COMMAND = "uv run mypy --strict src tests"
MISSING = (
    f"no job runs exactly `{REQUIRED_COMMAND}` in working-directory backend "
    "without if: or continue-on-error"
)
_JOB = re.compile(r"^  (?P<name>[\w-]+):\s*$")
_RUN = re.compile(r"^\s*(?:-\s+)?run:\s*(?P<command>.*?)\s*$")
_WORKDIR = re.compile(r"working-directory:\s*[\"']?(?P<dir>[^\s,}\"']+)")
_CONDITIONAL = re.compile(r"^\s*(?:-\s+)?(?:if|continue-on-error):")
_CHECKED_PACKAGES = ("src", "tests")


def _jobs(workflow_text: str) -> list[list[str]]:
    """The lines of each job under the top-level `jobs:` key."""
    jobs: list[list[str]] = []
    inside = False
    for line in workflow_text.splitlines():
        if line and not line[0].isspace():
            inside = line.rstrip() == "jobs:"
        elif inside and _JOB.match(line):
            jobs.append([])
        elif inside and jobs:
            jobs[-1].append(line)
    return jobs


def _runs_the_required_check(job: list[str]) -> bool:
    commands = [match["command"] for line in job if (match := _RUN.match(line))]
    directories = {match["dir"] for line in job for match in _WORKDIR.finditer(line)}
    return (
        REQUIRED_COMMAND in commands
        and directories == {"backend"}
        and not any(_CONDITIONAL.match(line) for line in job)
    )


def workflow_problem(workflow_text: str) -> str | None:
    """None when some job runs the required command as required, else why not."""
    return None if any(map(_runs_the_required_check, _jobs(workflow_text))) else MISSING


def _covers_checked_code(module: str) -> bool:
    return module.startswith("*") or module.split(".")[0] in _CHECKED_PACKAGES


def config_problems(config: Mapping[str, object]) -> list[str]:
    """pyproject [tool.mypy] settings that would drop src or tests from the check."""
    tool = config.get("tool")
    mypy = tool.get("mypy", {}) if isinstance(tool, Mapping) else {}
    if not isinstance(mypy, Mapping):
        return ["[tool.mypy] is not a table"]
    found = [
        f"[tool.mypy] {key} narrows what mypy checks" for key in ("exclude", "files") if key in mypy
    ]
    overrides = mypy.get("overrides", [])
    for override in overrides if isinstance(overrides, list) else []:
        if not isinstance(override, Mapping) or not override.get("ignore_errors"):
            continue
        modules = override.get("module", [])
        modules = [modules] if isinstance(modules, str) else list(modules)
        if any(map(_covers_checked_code, modules)):
            found.append(f"[[tool.mypy.overrides]] ignore_errors for {', '.join(modules)}")
    return found
