"""data-models section 1 Money: NUMERIC(14,2) <-> Decimal, floats rejected on bind."""

from decimal import Decimal
from typing import cast

import pytest
from sqlalchemy import Engine, Table, text
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column
from sqlalchemy.schema import CreateTable

from src.repository.base import Base, MoneyColumn


class _ProbeBase(DeclarativeBase):
    """Separate metadata so the probe table never leaks into the schema parity test."""


class _Probe(_ProbeBase):
    __tablename__ = "probe_money_column"
    id: Mapped[int] = mapped_column(primary_key=True)
    amount: Mapped[Decimal | None] = mapped_column(MoneyColumn(), nullable=True)


@pytest.fixture
def probe_table(engine: Engine) -> Engine:
    cast(Table, _Probe.__table__).create(engine)
    return engine


def test_ddl_is_numeric_14_2(engine: Engine) -> None:
    ddl = str(CreateTable(_Probe.__table__).compile(engine))  # type: ignore[arg-type]
    assert "NUMERIC(14, 2)" in ddl


def test_decimal_round_trips_exactly(probe_table: Engine) -> None:
    with Session(probe_table) as db_session:
        db_session.add(_Probe(id=1, amount=Decimal("1500000.50")))
        db_session.commit()
    with Session(probe_table) as db_session:
        value = db_session.get(_Probe, 1)
        assert value is not None
        assert isinstance(value.amount, Decimal)
        assert value.amount == Decimal("1500000.50")
        assert str(value.amount) == "1500000.50"


def test_values_are_quantised_to_two_places(probe_table: Engine) -> None:
    with Session(probe_table) as db_session:
        db_session.add(_Probe(id=1, amount=Decimal("10.005")))
        db_session.commit()
        assert db_session.execute(text("SELECT amount FROM probe_money_column")).scalar() == 10.01


def test_null_round_trips(probe_table: Engine) -> None:
    with Session(probe_table) as db_session:
        db_session.add(_Probe(id=1, amount=None))
        db_session.commit()
        db_session.expire_all()
        row = db_session.get(_Probe, 1)
        assert row is not None
        assert row.amount is None


@pytest.mark.parametrize("bad", [1.5, 0.1])
def test_float_is_rejected_and_nothing_persists(probe_table: Engine, bad: float) -> None:
    with Session(probe_table) as db_session:
        db_session.add(_Probe(id=2, amount=bad))
        with pytest.raises(Exception, match="float"):
            db_session.commit()
    with Session(probe_table) as db_session:
        assert db_session.execute(text("SELECT count(*) FROM probe_money_column")).scalar() == 0


def test_result_conversion_accepts_non_decimal_driver_values() -> None:
    column = MoneyColumn()
    assert column.process_result_value(12, None) == Decimal("12.00")  # type: ignore[arg-type]
    assert column.process_result_value(None, None) is None  # type: ignore[arg-type]


def test_base_is_a_declarative_base() -> None:
    assert "id_sequences" in Base.metadata.tables
