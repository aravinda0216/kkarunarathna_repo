"""E2-S3 AC4 / F043: only service/clock_service.py may read the wall clock (system-design 3.2)."""

import ast
from pathlib import Path

SRC = Path(__file__).resolve().parents[2] / "src"
ALLOWED = {"service/clock_service.py"}
CLOCK_METHODS = frozenset({"today", "now", "utcnow"})
CLOCK_CLASSES = frozenset({"date", "datetime"})


def wall_clock_calls(source: str) -> list[int]:
    """Line numbers of date.today()/datetime.now()/utcnow() calls, whatever the import style."""
    tree = ast.parse(source)
    modules: set[str] = set()  # names bound to the datetime module
    classes: set[str] = set()  # names bound to datetime.date / datetime.datetime
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            modules.update((a.asname or a.name) for a in node.names if a.name == "datetime")
        elif isinstance(node, ast.ImportFrom) and node.module == "datetime":
            classes.update((a.asname or a.name) for a in node.names if a.name in CLOCK_CLASSES)
    lines: list[int] = []
    for node in ast.walk(tree):
        if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)):
            continue
        if node.func.attr not in CLOCK_METHODS:
            continue
        owner = node.func.value
        via_class = isinstance(owner, ast.Name) and owner.id in classes
        via_module = (
            isinstance(owner, ast.Attribute)
            and owner.attr in CLOCK_CLASSES
            and isinstance(owner.value, ast.Name)
            and owner.value.id in modules
        )
        if via_class or via_module:
            lines.append(node.lineno)
    return sorted(lines)


def offending_calls(root: Path) -> list[str]:
    found: list[str] = []
    for path in sorted(root.rglob("*.py")):
        relative = path.relative_to(root).as_posix()
        if relative in ALLOWED:
            continue
        found.extend(
            f"{relative}:{line}" for line in wall_clock_calls(path.read_text(encoding="utf-8"))
        )
    return found


def test_only_the_clock_module_reads_the_wall_clock() -> None:
    assert offending_calls(SRC) == []


def test_clock_module_is_where_the_wall_clock_lives() -> None:
    assert wall_clock_calls((SRC / "service/clock_service.py").read_text(encoding="utf-8"))


def test_detector_flags_every_import_style() -> None:
    cases = [
        "from datetime import date\nX = date.today()",
        "from datetime import datetime\nX = datetime.now()",
        "import datetime\nX = datetime.datetime.now()",
        "import datetime\nX = datetime.date.today()",
        "import datetime as d\nX = d.datetime.utcnow()",
        "from datetime import datetime as dt\nX = dt.now()",
        "from datetime import date as D\nX = D.today()",
        "def f():\n    from datetime import datetime\n    return datetime.now()",
        "from datetime import UTC, datetime\nX = datetime.now(UTC)",
    ]
    for source in cases:
        assert wall_clock_calls(source), source


def test_detector_ignores_pure_date_arithmetic() -> None:
    clean = (
        "from datetime import date, datetime, timedelta\n"
        "a = date(2026, 1, 1) + timedelta(days=1)\n"
        "b = datetime.fromtimestamp(0)\n"
        "c = date.fromisoformat('2026-01-01')\n"
        "class Other:\n    def now(self): return 1\n"
        "d = Other().now()\n"
        "e = other.today()\n"
    )
    assert wall_clock_calls(clean) == []


def test_offending_calls_names_the_file(tmp_path: Path) -> None:
    (tmp_path / "service").mkdir()
    (tmp_path / "service/clock_service.py").write_text(
        "from datetime import date\nX = date.today()\n", encoding="utf-8"
    )
    (tmp_path / "service/zz_probe.py").write_text(
        "from datetime import date\nX = date.today()\n", encoding="utf-8"
    )
    assert offending_calls(tmp_path) == ["service/zz_probe.py:2"]
