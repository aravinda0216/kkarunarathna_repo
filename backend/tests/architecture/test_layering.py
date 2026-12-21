"""E11-S3 AC1: the layer rule (Types > Domain > Config > Repository > Service > API) as a test.

`layer_violations(root)` parses every module under `root` (a package directory named `src`
in production, a fixture tree in the detector tests) and reports each import of a higher layer.
"""

import ast
import sys
from pathlib import Path

import pytest

SRC = Path(__file__).resolve().parents[2] / "src"
LAYERS = {
    "types": 1,
    "domain": 2,
    "config": 3,
    "repository": 4,
    "service": 5,
    "api": 6,
    "main": 7,
}
DOMAIN_MODULES = {
    "eligibility_rules",
    "underwriting_rules",
    "policy_validator",
    "repayment_rules",
    "delinquency_rules",
}
DOMAIN_THIRD_PARTY = {"pydantic", "pydantic_core"}


def _layer_of(parts: list[str]) -> str | None:
    """Layer of a dotted path relative to the package root, e.g. ['service', 'x'] -> service."""
    return parts[0] if parts and parts[0] in LAYERS else None


def _module_parts(path: Path, root: Path) -> list[str]:
    parts = list(path.relative_to(root).with_suffix("").parts)
    return parts[:-1] if parts and parts[-1] == "__init__" else parts


def _imported_targets(
    tree: ast.AST, module: list[str], is_package: bool, package: str
) -> list[str]:
    """Layer names imported anywhere in the tree (top-level, lazy, TYPE_CHECKING)."""
    targets: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                targets.append(alias.name)
        elif isinstance(node, ast.ImportFrom):
            base = _resolve_from(node, module, is_package)
            targets.append(base)
            targets.extend(f"{base}.{alias.name}" for alias in node.names)
    prefix = f"{package}."
    return [t[len(prefix) :] for t in targets if t.startswith(prefix)]


def _resolve_from(node: ast.ImportFrom, module: list[str], is_package: bool) -> str:
    if node.level == 0:
        return node.module or ""
    anchor = module if is_package else module[:-1]
    anchor = anchor[: len(anchor) - (node.level - 1)] if node.level > 1 else anchor
    tail = [node.module] if node.module else []
    return ".".join(["src", *anchor, *tail])


def layer_violations(root: Path, package: str = "src") -> list[str]:
    found: list[str] = []
    for path in sorted(root.rglob("*.py")):
        module = _module_parts(path, root)
        own = _layer_of(module)
        if own is None:
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for target in sorted(
            set(_imported_targets(tree, module, path.name == "__init__.py", package))
        ):
            imported = _layer_of(target.split("."))
            if imported is not None and LAYERS[imported] > LAYERS[own]:
                found.append(
                    f"{path.relative_to(root).as_posix()}: {own} imports {imported} ({target})"
                )
    return found


def test_no_lower_layer_imports_a_higher_layer() -> None:
    assert layer_violations(SRC) == []


def test_every_source_directory_is_a_known_layer() -> None:
    packages = {p.name for p in SRC.iterdir() if p.is_dir() and not p.name.startswith("__")}
    assert packages <= set(LAYERS), packages - set(LAYERS)


def _tree(tmp_path: Path, files: dict[str, str]) -> Path:
    for name, text in files.items():
        target = tmp_path / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")
    return tmp_path


@pytest.mark.parametrize(
    ("file", "source", "expected"),
    [
        ("service/a.py", "from src.api.app import create_app", "service imports api"),
        ("repository/a.py", "import src.service.loan_service", "repository imports service"),
        ("types/a.py", "from src.config import settings", "types imports config"),
        ("config/a.py", "from src.repository.base import Base", "config imports repository"),
        ("service/a.py", "def f():\n    from src.api import app\n", "service imports api"),
        ("service/a.py", "from ..api import app", "service imports api"),
        ("repository/a.py", "from src import service", "repository imports service"),
        ("service/a.py", "from src.main import app", "service imports main"),
        ("domain/a.py", "from src.config import settings", "domain imports config"),
        ("types/a.py", "from src.domain.x import y", "types imports domain"),
    ],
)
def test_detector_flags_upward_imports(
    tmp_path: Path, file: str, source: str, expected: str
) -> None:
    root = _tree(tmp_path, {file: source + "\n"})
    violations = layer_violations(root)
    assert violations, f"{source!r} not detected"
    assert any(expected in v for v in violations), violations


def test_detector_allows_downward_and_same_layer_imports(tmp_path: Path) -> None:
    root = _tree(
        tmp_path,
        {
            "api/a.py": "from src.service.x import y\nfrom src.types.z import w",
            "service/a.py": "from src.repository.r import q\nfrom . import sibling",
            "repository/a.py": "from src.config.c import d\nimport sqlalchemy",
        },
    )
    assert layer_violations(root) == []


def domain_import_violations(domain: Path) -> list[str]:
    """Imports in src/domain that are not stdlib, pydantic, src.types or src.domain."""
    found: list[str] = []
    for path in sorted(domain.glob("*.py")):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            names: list[str] = []
            if isinstance(node, ast.Import):
                names = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                names = [node.module]
            for name in names:
                top = name.split(".")[0]
                if top == "src":
                    ok = name.split(".")[1:2] in (["types"], ["domain"])
                else:
                    ok = top in sys.stdlib_module_names or top in DOMAIN_THIRD_PARTY
                if not ok:
                    found.append(f"{path.name}: {name}")
    return found


def test_domain_layer_holds_the_rule_modules() -> None:
    present = {p.stem for p in (SRC / "domain").glob("*.py")}
    assert present >= DOMAIN_MODULES, DOMAIN_MODULES - present


def test_domain_is_pure() -> None:
    assert domain_import_violations(SRC / "domain") == []


def test_domain_purity_detector(tmp_path: Path) -> None:
    root = _tree(
        tmp_path,
        {
            "a.py": "import fastapi\nfrom sqlalchemy.orm import Session\nfrom src.config import x",
            "b.py": "from decimal import Decimal\nfrom pydantic import BaseModel\n"
            "from src.types.enums import Bucket\nfrom src.domain.a import y",
        },
    )
    assert domain_import_violations(root) == [
        "a.py: fastapi",
        "a.py: sqlalchemy.orm",
        "a.py: src.config",
    ]
