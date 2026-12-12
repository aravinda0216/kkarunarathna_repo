"""data-models section 1 / system-design 7.2 layer 2: AppendOnlyMixin mapper events."""

from collections.abc import Iterator

import pytest
from sqlalchemy import Engine, Text, text
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column

from src.repository.base import AppendOnlyMixin, Base
from src.types.errors import AppendOnlyViolationError, DomainError


class _ProbeBase(DeclarativeBase):
    """Separate metadata so the probe tables never reach the schema-parity test."""


class _Ledger(AppendOnlyMixin, _ProbeBase):
    __tablename__ = "zz_append_only_probe"

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    note: Mapped[str] = mapped_column(Text)


class _Narrow(AppendOnlyMixin, _ProbeBase):
    """Overrides the update hook the way PolicyVersionRow does."""

    __tablename__ = "zz_append_only_narrow"

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    note: Mapped[str] = mapped_column(Text)

    def _guard_update(self) -> None:
        return None


@pytest.fixture
def probe_session(engine: Engine) -> Iterator[Session]:
    with engine.begin() as connection:
        connection.execute(
            text("CREATE TABLE zz_append_only_probe (id TEXT PRIMARY KEY, note TEXT)")
        )
        connection.execute(
            text("CREATE TABLE zz_append_only_narrow (id TEXT PRIMARY KEY, note TEXT)")
        )
    with Session(engine, expire_on_commit=False) as session:
        yield session


def test_violation_error_is_a_domain_error() -> None:
    err = AppendOnlyViolationError()
    assert isinstance(err, DomainError)
    assert err.code == "APPEND_ONLY_VIOLATION"
    assert "append-only" in err.message.lower()


def test_insert_is_allowed(probe_session: Session) -> None:
    probe_session.add(_Ledger(id="a", note="first"))
    probe_session.commit()
    assert probe_session.get(_Ledger, "a") is not None


def test_orm_update_raises(probe_session: Session) -> None:
    probe_session.add(_Ledger(id="a", note="first"))
    probe_session.commit()
    row = probe_session.get(_Ledger, "a")
    assert row is not None
    row.note = "tampered"
    with pytest.raises(AppendOnlyViolationError, match="_Ledger"):
        probe_session.flush()
    probe_session.rollback()
    assert probe_session.execute(text("SELECT note FROM zz_append_only_probe")).scalar() == "first"


def test_orm_delete_raises(probe_session: Session) -> None:
    probe_session.add(_Ledger(id="a", note="first"))
    probe_session.commit()
    row = probe_session.get(_Ledger, "a")
    assert row is not None
    probe_session.delete(row)
    with pytest.raises(AppendOnlyViolationError, match="cannot be deleted"):
        probe_session.flush()
    probe_session.rollback()
    assert probe_session.execute(text("SELECT COUNT(*) FROM zz_append_only_probe")).scalar() == 1


def test_subclass_can_override_the_update_hook_but_not_the_delete_hook(
    probe_session: Session,
) -> None:
    probe_session.add(_Narrow(id="n", note="first"))
    probe_session.commit()
    row = probe_session.get(_Narrow, "n")
    assert row is not None
    row.note = "changed"
    probe_session.flush()
    probe_session.delete(row)
    with pytest.raises(AppendOnlyViolationError):
        probe_session.flush()
    probe_session.rollback()


def test_plain_models_are_unaffected(engine: Engine) -> None:
    assert not issubclass(Base, AppendOnlyMixin)
