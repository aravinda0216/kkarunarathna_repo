"""Traceability: every acceptance test names its AC ID (docstring + `ac` marker), and every
Playwright `@AC-NN` tag refers to an AC defined in specs/app_spec.md."""

import ast
import re
import tomllib
from pathlib import Path

BACKEND = Path(__file__).parents[2]
REPO = BACKEND.parent
ACCEPTANCE = BACKEND / "tests" / "acceptance"
E2E_TESTS = REPO / "e2e" / "tests"
AC_FILE = re.compile(r"^test_ac(\d{2})_\w+\.py$")
E2E_TAG = re.compile(r"@(AC-\d{2})\b")


def _ini_options() -> dict[str, object]:
    data = tomllib.loads((BACKEND / "pyproject.toml").read_text(encoding="utf-8"))
    options: dict[str, object] = data["tool"]["pytest"]["ini_options"]
    return options


def _acceptance_files() -> list[tuple[str, Path]]:
    found = []
    for path in sorted(ACCEPTANCE.glob("test_ac*.py")):
        match = AC_FILE.match(path.name)
        assert match, f"{path.name} does not follow test_acNN_<slug>.py"
        found.append((f"AC-{match.group(1)}", path))
    return found


def module_ac_marker(tree: ast.Module) -> str | None:
    """The argument of a module-level `pytestmark = pytest.mark.ac("AC-NN")`, if any."""
    for node in tree.body:
        if not isinstance(node, ast.Assign):
            continue
        if not any(isinstance(t, ast.Name) and t.id == "pytestmark" for t in node.targets):
            continue
        call = node.value
        if (
            isinstance(call, ast.Call)
            and isinstance(call.func, ast.Attribute)
            and call.func.attr == "ac"
            and len(call.args) == 1
            and isinstance(call.args[0], ast.Constant)
            and isinstance(call.args[0].value, str)
        ):
            return call.args[0].value
    return None


def test_ac_marker_is_registered_and_markers_are_strict() -> None:
    options = _ini_options()
    markers = options.get("markers", [])
    assert isinstance(markers, list)
    assert any(str(m).startswith("ac(") or str(m).startswith("ac:") for m in markers)
    assert "--strict-markers" in str(options.get("addopts", ""))


def test_there_is_one_acceptance_file_per_ac() -> None:
    ids = [ac for ac, _ in _acceptance_files()]
    assert ids == [f"AC-{n:02d}" for n in range(1, 11)]


def test_each_acceptance_file_names_its_ac_in_docstring_and_marker() -> None:
    for ac, path in _acceptance_files():
        tree = ast.parse(path.read_text(encoding="utf-8"))
        docstring = ast.get_docstring(tree) or ""
        assert docstring.startswith(ac), f"{path.name}: docstring must start with {ac}"
        assert module_ac_marker(tree) == ac, (
            f"{path.name}: needs pytestmark = pytest.mark.ac({ac!r})"
        )


def test_marker_detector() -> None:
    tagged = ast.parse('import pytest\npytestmark = pytest.mark.ac("AC-04")\n')
    untagged = ast.parse("import pytest\npytestmark = pytest.mark.integration\n")
    assert module_ac_marker(tagged) == "AC-04"
    assert module_ac_marker(untagged) is None


def test_playwright_ac_tags_name_defined_acs() -> None:
    defined = set(
        re.findall(r"^\| (AC-\d{2}) \|", (REPO / "specs" / "app_spec.md").read_text(), re.M)
    )
    tags = {
        tag
        for spec in E2E_TESTS.rglob("*.spec.ts")
        for tag in E2E_TAG.findall(spec.read_text(encoding="utf-8"))
    }
    assert defined == {f"AC-{n:02d}" for n in range(1, 11)}
    assert tags, "no Playwright test carries an @AC-NN tag"
    assert tags <= defined, tags - defined
