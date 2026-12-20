"""system-design 7.3: ORM metadata must not drift from the migrated schema.

Only tables that already have an ORM model are compared; later stories add models and
this test then covers them automatically (models/__init__.py imports every module).
"""

from typing import Any

from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import Column, Engine, Integer, MetaData, Table, Text, inspect

import src.repository.models  # noqa: F401  (registers every ORM model on Base.metadata)
from src.repository.base import Base


def schema_drift(engine: Engine, metadata: MetaData) -> list[Any]:
    """Differences for tables present in `metadata` (unmapped tables are ignored)."""
    with engine.connect() as connection:
        context = MigrationContext.configure(connection, opts={"compare_type": True})
        diffs = compare_metadata(context, metadata)
    return [diff for diff in _flatten(diffs) if _table_of(diff) in metadata.tables]


def _flatten(diffs: list[Any]) -> list[tuple[Any, ...]]:
    flat: list[tuple[Any, ...]] = []
    for diff in diffs:
        flat.extend(_flatten(diff) if isinstance(diff, list) else [diff])
    return flat


def _table_of(diff: tuple[Any, ...]) -> str | None:
    """Table name a diff concerns; None for diffs about tables absent from the database."""
    if diff[0] in ("add_table", "remove_table"):
        return None if diff[0] == "remove_table" else str(diff[1].name)
    if isinstance(diff[2] if len(diff) > 2 else None, str):
        return str(diff[2])
    return str(diff[1].table.name)


def test_orm_models_match_the_migrated_schema(engine: Engine) -> None:
    assert Base.metadata.tables, "at least id_sequences must be mapped"
    assert schema_drift(engine, Base.metadata) == []


def test_drift_in_a_mapped_table_is_detected(engine: Engine) -> None:
    drifted = MetaData()
    Table(
        "id_sequences",
        drifted,
        Column("prefix", Text, primary_key=True),
        Column("next_value", Integer, nullable=False),
        Column("surprise", Text),
    )
    diffs = schema_drift(engine, drifted)
    assert [diff[0] for diff in diffs] == ["add_column"]


def test_unmapped_tables_are_ignored(engine: Engine) -> None:
    only_sequences = MetaData()
    Table(
        "id_sequences",
        only_sequences,
        Column("prefix", Text, primary_key=True),
        Column("next_value", Integer, nullable=False),
    )
    assert schema_drift(engine, only_sequences) == []


def unmodelled_tables(engine: Engine, metadata: MetaData) -> list[str]:
    """Migrated tables (alembic and sqlite bookkeeping excluded) with no ORM model."""
    migrated = set(inspect(engine).get_table_names())
    return sorted(name for name in migrated - set(metadata.tables) if name != "alembic_version")


def test_every_migrated_table_has_an_orm_model(engine: Engine) -> None:
    """E11-S3 AC6 / component map: strict, no unmapped table may hide from the drift check."""
    assert migrated_table_count(engine) > 10
    assert unmodelled_tables(engine, Base.metadata) == []


def migrated_table_count(engine: Engine) -> int:
    return len(inspect(engine).get_table_names())


def test_a_migrated_table_without_a_model_is_detected(engine: Engine) -> None:
    only_sequences = MetaData()
    Table("id_sequences", only_sequences, Column("prefix", Text, primary_key=True))
    missing = unmodelled_tables(engine, only_sequences)
    assert "loans" in missing
    assert "id_sequences" not in missing
