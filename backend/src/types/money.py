"""Decimal-only money and rate types. Floats are rejected everywhere (NFR-01, BR-13)."""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal, InvalidOperation, localcontext
from typing import Any, Self

from pydantic import GetCoreSchemaHandler
from pydantic_core import PydanticCustomError, core_schema

_TWO_PLACES = Decimal("0.01")
_PRECISION = 80


class _FixedPoint(Decimal):
    """Decimal quantised to 2 places with ROUND_HALF_UP; serialises to a JSON string."""

    def __new__(cls, value: Decimal | str | int) -> Self:
        if isinstance(value, bool) or not isinstance(value, Decimal | str | int):
            raise TypeError(
                f"{cls.__name__} requires Decimal, str or int, not {type(value).__name__}"
            )
        try:
            raw = Decimal(value)
        except InvalidOperation as exc:
            raise ValueError(f"Invalid decimal value: {value!r}") from exc
        if not raw.is_finite():
            raise ValueError(f"Value must be finite: {value!r}")
        with localcontext() as ctx:
            ctx.prec = _PRECISION
            quantised = raw.quantize(_TWO_PLACES, rounding=ROUND_HALF_UP)
        return super().__new__(cls, quantised)

    @classmethod
    def __get_pydantic_core_schema__(
        cls, _source: type[Any], _handler: GetCoreSchemaHandler
    ) -> core_schema.CoreSchema:
        def validate(value: Any) -> _FixedPoint:
            if isinstance(value, cls):
                return value
            try:
                return cls(value)
            except TypeError as exc:
                raise PydanticCustomError("money_type", "{detail}", {"detail": str(exc)}) from exc
            except ValueError as exc:
                raise PydanticCustomError("money_value", "{detail}", {"detail": str(exc)}) from exc

        return core_schema.no_info_plain_validator_function(
            validate,
            serialization=core_schema.plain_serializer_function_ser_schema(
                str, return_schema=core_schema.str_schema(), when_used="json"
            ),
        )


class Money(_FixedPoint):
    """Currency amount with exactly 2 decimal places."""


class Rate(_FixedPoint):
    """Annual percentage rate with exactly 2 decimal places."""
