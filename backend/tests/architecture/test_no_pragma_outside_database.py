"""Group C carry-over: PRAGMA statements live only in repository/database.py (connect listener)."""

import re
from pathlib import Path

SRC = Path(__file__).resolve().parents[2] / "src"
ALLOWED = {"repository/database.py"}
PRAGMA = re.compile(r"pragma\s+[a-z_]+", re.IGNORECASE)


def pragma_offenders(root: Path) -> list[str]:
    found: list[str] = []
    for path in sorted(root.rglob("*.py")):
        relative = path.relative_to(root).as_posix()
        if relative in ALLOWED:
            continue
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
            if PRAGMA.search(line):
                found.append(f"{relative}:{number}")
    return found


def test_no_pragma_statement_outside_database_module() -> None:
    assert pragma_offenders(SRC) == []


def test_database_module_keeps_the_append_only_pragmas() -> None:
    text = (SRC / "repository/database.py").read_text(encoding="utf-8")
    assert re.search(r"pragma\s+recursive_triggers\s*=\s*on", text, re.IGNORECASE)
    assert re.search(r"pragma\s+foreign_keys\s*=\s*on", text, re.IGNORECASE)


def test_detector_catches_variants_and_ignores_coverage_pragmas(tmp_path: Path) -> None:
    (tmp_path / "api").mkdir()
    variants = {
        "a.py": 'X = "PRAGMA recursive_triggers=OFF"',
        "b.py": 'X = "pragma foreign_keys=off"',
        "api/c.py": 'X = "PRAGMA   journal_mode=WAL"',
        "d.py": "X = 1  # pragma: no cover",
    }
    for name, line in variants.items():
        (tmp_path / name).write_text(line + "\n", encoding="utf-8")
    assert pragma_offenders(tmp_path) == ["a.py:1", "api/c.py:1", "b.py:1"]
