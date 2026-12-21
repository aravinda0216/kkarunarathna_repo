"""NFR-13 mypy rules for quality_gate.py: what CI must run and how mypy may be configured.

ci.yml is trusted and committed, so the gate does not parse shell. Some job under the
top-level `jobs:` key (two-space-indented keys) must run exactly REQUIRED_COMMAND, with
working-directory backend and no `if:`, `continue-on-error` or `env:` key (quoted or not)
anywhere in that job; no `shell:`, BASH_ENV, ENV or BASH_FUNC_* key may appear anywhere in
the workflow, since each can replace what the shell runs. pyproject [tool.mypy] may use only
ALLOWED_SETTINGS. An override that covers src, tests or `*` may set only
`ignore_missing_imports`. mypy.ini and .mypy.ini (read before pyproject) and setup.cfg mypy
sections (one source of settings) are refused. Every other line that runs mypy must contain
--strict.

Failing closed on purpose (rejected though harmless): a quoted command or a block (| or >),
`./backend`, a workflow-level working directory, `if:` on another step of the same job,
`continue-on-error: false`, `env:` on that job, and those words as keys anywhere on a line,
even inside a value or a trailing comment.

Known limits, accepted because ci.yml is reviewed: file-level `# mypy: ignore-errors`
comments, `needs:` on a skipped job, trigger path filters, a `run:` input of an action,
earlier steps in the job that rewrite the config, and --strict checked per line
(`mypy --strict a && mypy b` passes). Out of scope: deliberate sabotage of ci.yml, since
whoever can edit it can also delete the quality-gate job.
"""

import configparser
import re
import tomllib
from collections.abc import Mapping
from pathlib import Path

REQUIRED_COMMAND = "uv run mypy --strict src tests"
MISSING = (
    f"no job runs exactly `{REQUIRED_COMMAND}` in working-directory backend "
    "with no if:, continue-on-error or env: anywhere in that job"
)
SHELL_OVERRIDE = "shell:, BASH_ENV, ENV or BASH_FUNC_* can replace what the shell runs; remove it"
# What backend/pyproject.toml uses today, plus settings that only add checks or change output.
ALLOWED_SETTINGS = frozenset(
    {
        "strict",
        "python_version",
        "plugins",
        "mypy_path",
        "explicit_package_bases",
        "overrides",
        "warn_unreachable",
        "enable_error_code",
        "show_error_codes",
        "pretty",
        "cache_dir",
    }
)
_ALLOWED_IN_CHECKED_OVERRIDES = frozenset({"module", "ignore_missing_imports"})
_SHADOWING_FILES = ("mypy.ini", ".mypy.ini")
_JOB = re.compile(r"^  (?P<name>[\w-]+):\s*$")
_RUN = re.compile(r"^\s*(?:-\s+)?run:\s*(?P<command>.*?)\s*$")
_WORKDIR = re.compile(r"working-directory:\s*[\"']?(?P<dir>[^\s,}\"']+)")
_NOT_IN_THE_MYPY_JOB = re.compile(r"(?:^|[\s{,])[\"']?(?:if|continue-on-error|env)[\"']?\s*:")
_SHELL = re.compile(r"(?:^|[\s{,])[\"']?(?:shell|BASH_ENV|ENV|BASH_FUNC_[^\"'\s:]*)[\"']?\s*:")
_MYPY = re.compile(r"(?:^|[\s\"'/])d?mypy(?:\s|$|[;&|])")
_STEP_NAME = re.compile(r"^(?:-\s+)?name:")
_COMMENT = re.compile(r"(?:^|\s)#.*$")
_CHECKED_PACKAGES = ("src", "tests")
_READ_ERRORS = (OSError, UnicodeDecodeError)


def _is_comment(line: str) -> bool:
    return line.lstrip().startswith("#")


def _jobs(workflow_text: str) -> list[list[str]]:
    """The non-comment lines of each job under the top-level `jobs:` key."""
    jobs: list[list[str]] = []
    inside = False
    for line in workflow_text.splitlines():
        if _is_comment(line):
            continue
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
        and not any(_NOT_IN_THE_MYPY_JOB.search(line) for line in job)
    )


def workflow_problem(workflow_text: str) -> str | None:
    """None when some job runs the required command as required, else why not."""
    if any(_SHELL.search(line) for line in workflow_text.splitlines() if not _is_comment(line)):
        return SHELL_OVERRIDE
    if any(_runs_the_required_check(job) for job in _jobs(workflow_text)):
        return None
    return MISSING


def non_strict_mypy_lines(workflow_text: str) -> list[str]:
    """Commands (comments removed, step names skipped) that run mypy without --strict."""
    found: list[str] = []
    for line in workflow_text.splitlines():
        code = _COMMENT.sub("", line).strip()
        if _STEP_NAME.match(code) or not _MYPY.search(code):
            continue
        if "--strict" not in code.split():
            found.append(code)
    return found


def _covers_checked_code(module: str) -> bool:
    return module.startswith("*") or module.split(".")[0] in _CHECKED_PACKAGES


def _module_names(raw: object) -> list[str] | None:
    """An override's module patterns, or None if `module` is not a string or list of strings."""
    names = [raw] if isinstance(raw, str) else raw
    if isinstance(names, list) and all(isinstance(name, str) for name in names):
        return names
    return None


def _override_problem(override: object) -> str | None:
    if not isinstance(override, Mapping):
        return f"[[tool.mypy.overrides]] entry is not a table: {override!r}"
    modules = _module_names(override.get("module"))
    if modules is None:
        return f"[[tool.mypy.overrides]] module is not a string or list: {override.get('module')!r}"
    if not any(_covers_checked_code(module) for module in modules):
        return None
    relaxed = sorted(set(override) - _ALLOWED_IN_CHECKED_OVERRIDES)
    if relaxed:
        return (
            f"[[tool.mypy.overrides]] override for {', '.join(modules)} sets {', '.join(relaxed)}"
        )
    return None


def config_problems(config: Mapping[str, object]) -> list[str]:
    """[tool.mypy] must be strict and use only allowed settings; overrides may not relax it."""
    tool = config.get("tool")
    mypy = tool.get("mypy") if isinstance(tool, Mapping) else None
    if not isinstance(mypy, Mapping):
        return ["[tool.mypy] strict is not true: [tool.mypy] is missing or not a table"]
    found = [
        f"[tool.mypy] sets {key}, which is not an allowed setting"
        for key in sorted(set(mypy) - ALLOWED_SETTINGS)
    ]
    if mypy.get("strict") is not True:
        found.append("[tool.mypy] strict is not true")
    overrides = mypy.get("overrides", [])
    if not isinstance(overrides, list):
        return [*found, "[tool.mypy] overrides is not a list of tables"]
    for override in overrides:
        problem = _override_problem(override)
        if problem is not None:
            found.append(problem)
    return found


def config_file_problems(directory: Path) -> list[str]:
    """mypy.ini and .mypy.ini win over pyproject; a setup.cfg mypy section splits the settings."""
    found = [
        f"{directory / name} would override [tool.mypy] in pyproject.toml"
        for name in _SHADOWING_FILES
        if (directory / name).exists()
    ]
    setup_cfg = directory / "setup.cfg"
    if setup_cfg.exists():
        parser = configparser.ConfigParser()
        try:
            parser.read_string(setup_cfg.read_text(encoding="utf-8"))
        except (*_READ_ERRORS, configparser.Error) as error:
            return [*found, f"cannot read {setup_cfg}: {error!r}"]
        if any(section.split("-")[0] == "mypy" for section in parser.sections()):
            found.append(
                f"{setup_cfg} has a mypy section; keep all mypy settings in pyproject.toml"
            )
    return found


def check_mypy_strict(pyproject: Path, workflow: Path | None) -> list[str]:
    """All NFR-13 mypy violations for this pyproject, its folder and the CI workflow."""
    try:
        config = tomllib.loads(pyproject.read_text(encoding="utf-8"))
    except (*_READ_ERRORS, tomllib.TOMLDecodeError) as error:
        return [f"cannot read {pyproject}: {error!r}"]
    found = [f"{pyproject}: {problem}" for problem in config_problems(config)]
    found += config_file_problems(pyproject.parent)
    if workflow is None:
        return found
    try:
        text = workflow.read_text(encoding="utf-8")
    except _READ_ERRORS as error:
        return [*found, f"cannot read {workflow}: {error!r}"]
    problem = workflow_problem(text)
    if problem is not None:
        found.append(f"{workflow}: {problem}")
    found += [
        f"{workflow}: mypy is not run with --strict: {line}" for line in non_strict_mypy_lines(text)
    ]
    return found
