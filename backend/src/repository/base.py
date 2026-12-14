"""Declarative base and the Decimal-only money column type (data-models.md section 1)."""

from decimal import Decimal
from typing import Any

from sqlalchemy import Connection, Dialect, Numeric, event
from sqlalchemy.orm import DeclarativeBase, Mapper
from sqlalchemy.types import TypeDecorator

from src.types.errors import AppendOnlyViolationError
from src.types.money import Money


class Base(DeclarativeBase):
    """Declarative base for every ORM model."""


class MoneyColumn(TypeDecorator[Decimal]):
    """NUMERIC(14,2) mapped to Decimal; floats are rejected on bind (NFR-01)."""

    impl = Numeric(14, 2)
    cache_ok = True

    def process_bind_param(self, value: Decimal | None, dialect: Dialect) -> Decimal | None:
        if value is None:
            return None
        return Money(value)  # Money rejects float/bool and quantises to 2 places

    def process_result_value(self, value: Any, dialect: Dialect) -> Decimal | None:
        if value is None:
            return None
        return Money(value if isinstance(value, Decimal) else str(value))


class AppendOnlyMixin:
    """ORM layer 2 of the append-only guarantee (system-design 7.2).

    Mapper events call the two guard hooks before any UPDATE or DELETE is emitted. By
    default both refuse; a subclass that permits a narrow update overrides `_guard_update`.
    """

    def _guard_update(self) -> None:
        raise AppendOnlyViolationError(f"{type(self).__name__} rows are append-only")

    def _guard_delete(self) -> None:
        raise AppendOnlyViolationError(f"{type(self).__name__} rows cannot be deleted")


@event.listens_for(AppendOnlyMixin, "before_update", propagate=True)
def _before_update(_mapper: Mapper[Any], _connection: Connection, target: AppendOnlyMixin) -> None:
    target._guard_update()


@event.listens_for(AppendOnlyMixin, "before_delete", propagate=True)
def _before_delete(_mapper: Mapper[Any], _connection: Connection, target: AppendOnlyMixin) -> None:
    target._guard_delete()
