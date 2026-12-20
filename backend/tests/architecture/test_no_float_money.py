"""E11-S3 AC2: no float money or rate fields in ORM models, pydantic schemas or view types.

Two independent checks: a source (AST) scan that names every offending field, and a runtime
check over the live SQLAlchemy metadata and pydantic model fields (catches aliases/indirection).
"""

import ast
import importlib
import pkgutil
import typing
from pathlib import Path
from types import ModuleType

import pytest
from pydantic import BaseModel
from sqlalchemy import Float, MetaData
from sqlalchemy.types import DOUBLE, REAL

import src.repository.models  # noqa: F401  (registers every ORM model)
from src.repository.base import Base

SRC = Path(__file__).resolve().parents[2] / "src"
SCANNED_DIRS = ("repository/models", "api/schemas", "types/views")
FLOAT_COLUMN_TYPES = {"Float", "FLOAT", "REAL", "DOUBLE", "DOUBLE_PRECISION"}


def _names(node: ast.AST) -> set[str]:
    """Every identifier (and string-annotation identifier) used inside an expression."""
    found: set[str] = set()
    for child in ast.walk(node):
        if isinstance(child, ast.Name):
            found.add(child.id)
        elif isinstance(child, ast.Attribute):
            found.add(child.attr)
        elif isinstance(child, ast.Constant) and isinstance(child.value, str):
            found.update(
                part
                for part in child.value.replace("|", " ")
                .replace("[", " ")
                .replace("]", " ")
                .replace(",", " ")
                .split()
            )
    return found


def float_fields(root: Path, subdirs: tuple[str, ...] = SCANNED_DIRS) -> list[str]:
    """`file:Class.field` for each float annotation or Float-family column type."""
    found: list[str] = []
    for subdir in subdirs:
        for path in sorted((root / subdir).rglob("*.py")):
            tree = ast.parse(path.read_text(encoding="utf-8"))
            for cls in (n for n in ast.walk(tree) if isinstance(n, ast.ClassDef)):
                for stmt in cls.body:
                    if not isinstance(stmt, ast.AnnAssign) or not isinstance(stmt.target, ast.Name):
                        continue
                    used = _names(stmt.annotation) | (_names(stmt.value) if stmt.value else set())
                    if "float" in used or used & FLOAT_COLUMN_TYPES:
                        found.append(
                            f"{path.relative_to(root).as_posix()}:{cls.name}.{stmt.target.id}"
                        )
    return found


def _pydantic_models() -> list[type[BaseModel]]:
    models: list[type[BaseModel]] = []
    for package in ("src.api.schemas", "src.types.views"):
        base: ModuleType = importlib.import_module(package)
        for info in pkgutil.iter_modules(base.__path__):
            module = importlib.import_module(f"{package}.{info.name}")
            models.extend(
                value
                for value in vars(module).values()
                if isinstance(value, type)
                and issubclass(value, BaseModel)
                and value.__module__ == module.__name__
            )
    return models


def _contains_float(annotation: object) -> bool:
    if annotation is float:
        return True
    return any(_contains_float(arg) for arg in typing.get_args(annotation))


def test_no_float_annotation_in_models_or_schemas() -> None:
    assert float_fields(SRC) == []


def float_columns(metadata: MetaData) -> list[str]:
    """`table.column` for each column whose (underlying) SQL type is a float type."""
    return [
        f"{table.name}.{column.name}"
        for table in metadata.tables.values()
        for column in table.columns
        if isinstance(getattr(column.type, "impl", column.type), Float | REAL | DOUBLE)
    ]


def test_no_float_column_type_in_orm_metadata() -> None:
    assert Base.metadata.tables
    assert float_columns(Base.metadata) == []


def test_float_column_detector_sees_float_and_wrapped_float() -> None:
    from sqlalchemy import Column, Numeric, Table
    from sqlalchemy.types import TypeDecorator

    class Wrapped(TypeDecorator[float]):
        impl = Float
        cache_ok = True

    fixture = MetaData()
    Table("t", fixture, Column("a", Float), Column("b", Wrapped), Column("c", Numeric(14, 2)))
    assert float_columns(fixture) == ["t.a", "t.b"]


def test_no_float_in_pydantic_runtime_fields() -> None:
    models = _pydantic_models()
    assert models, "no pydantic models discovered"
    offenders = [
        f"{model.__name__}.{name}"
        for model in models
        for name, field in model.model_fields.items()
        if _contains_float(field.annotation)
    ]
    assert offenders == []


@pytest.mark.parametrize(
    ("subdir", "source", "field"),
    [
        ("api/schemas", "class Req(BaseModel):\n    amount: float\n", "Req.amount"),
        (
            "api/schemas",
            "class Req(BaseModel):\n    annual_rate: float | None = None\n",
            "Req.annual_rate",
        ),
        ("api/schemas", "class Req(BaseModel):\n    fee: Optional[float] = None\n", "Req.fee"),
        ("types/views", "class V(BaseModel):\n    emi: 'float'\n", "V.emi"),
        (
            "repository/models",
            "class M(Base):\n    amount: Mapped[float] = mapped_column(Numeric)\n",
            "M.amount",
        ),
        (
            "repository/models",
            "class M(Base):\n    rate: Mapped[Decimal] = mapped_column(Float)\n",
            "M.rate",
        ),
        (
            "repository/models",
            "class M(Base):\n    rate: Mapped[Decimal] = mapped_column(sa.REAL)\n",
            "M.rate",
        ),
    ],
)
def test_scanner_names_the_offending_field(
    tmp_path: Path, subdir: str, source: str, field: str
) -> None:
    target = tmp_path / subdir
    target.mkdir(parents=True)
    (target / "fixture.py").write_text(source, encoding="utf-8")
    offenders = float_fields(tmp_path)
    assert [o for o in offenders if o.endswith(field)], offenders


def test_scanner_accepts_decimal_and_money_fields(tmp_path: Path) -> None:
    target = tmp_path / "api/schemas"
    target.mkdir(parents=True)
    (target / "ok.py").write_text(
        "class Ok(BaseModel):\n    amount: Money\n    rate: Decimal\n    n: int\n", encoding="utf-8"
    )
    assert float_fields(tmp_path) == []
