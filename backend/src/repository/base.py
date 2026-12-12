"""Declarative base and the Decimal-only money column type (data-models.md section 1)."""

from decimal import Decimal
from typing import Any

from sqlalchemy import Dialect, Numeric
from sqlalchemy.orm import DeclarativeBase
from sqlalchemy.types import TypeDecorator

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
