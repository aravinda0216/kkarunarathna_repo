"""E2-S3 AC1-AC3 / F039-F042: the business-date clock."""

from datetime import UTC, date, datetime, timedelta

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from src.repository.clock_repository import ClockRepository
from src.service.clock_service import ClockService
from src.types.errors import NotFoundError, ValidationError


@pytest.fixture
def clock(session: Session) -> ClockService:
    service = ClockService(session)
    service.initialise(date(2026, 12, 12))
    return service


def test_initialise_defaults_to_the_real_date_and_clears_last_eod(session: Session) -> None:
    service = ClockService(session)
    chosen = service.initialise()
    assert abs((chosen - date.today()).days) <= 1
    assert service.today() == chosen
    row = session.execute(
        text("SELECT id, last_eod_business_date, last_eod_run_at FROM business_date")
    ).one()
    assert tuple(row) == (1, None, None)


def test_initialise_twice_keeps_a_single_row_and_resets_eod(
    clock: ClockService, session: Session
) -> None:
    clock.record_eod_run()
    clock.initialise(date(2027, 1, 1))
    rows = session.execute(
        text("SELECT business_date, last_eod_business_date FROM business_date")
    ).all()
    assert [tuple(r) for r in rows] == [("2027-01-01", None)]


def test_second_singleton_row_is_rejected(clock: ClockService, session: Session) -> None:
    with pytest.raises(IntegrityError):
        session.execute(
            text(
                "INSERT INTO business_date (id, business_date, updated_at) "
                "VALUES (2, '2026-01-01', '2026-01-01')"
            )
        )


def test_today_returns_a_plain_date(clock: ClockService) -> None:
    assert type(clock.today()) is date
    assert clock.today() == date(2026, 12, 12)


def test_today_before_initialisation_is_not_found(session: Session) -> None:
    with pytest.raises(NotFoundError):
        ClockService(session).today()


def test_now_utc_is_naive_utc() -> None:
    now = ClockService.now_utc()
    assert now.tzinfo is None
    assert abs((now - datetime.now(UTC).replace(tzinfo=None)).total_seconds()) < 5


@pytest.mark.parametrize("days", [1, 30, 366])
def test_advance_moves_by_exactly_n_days(clock: ClockService, days: int) -> None:
    assert clock.advance(days) == date(2026, 12, 12) + timedelta(days=days)
    assert clock.today() == date(2026, 12, 12) + timedelta(days=days)


@pytest.mark.parametrize("bad", [0, -1, -366, 367, 1000, True, 1.5, "5", None, [1]])
def test_advance_rejects_invalid_input_and_does_not_move(clock: ClockService, bad: object) -> None:
    with pytest.raises(ValidationError):
        clock.advance(bad)  # type: ignore[arg-type]
    assert clock.today() == date(2026, 12, 12)


def test_advance_crosses_leap_day(clock: ClockService) -> None:
    clock.initialise(date(2028, 2, 28))
    assert clock.advance(1) == date(2028, 2, 29)
    assert clock.advance(1) == date(2028, 3, 1)


def test_record_eod_run_stamps_the_business_date_not_the_wall_clock(
    clock: ClockService, session: Session
) -> None:
    clock.initialise(date(2030, 6, 15))
    assert clock.record_eod_run() == date(2030, 6, 15)
    clock.advance(5)
    row = session.execute(
        text("SELECT last_eod_business_date, last_eod_run_at FROM business_date")
    ).one()
    assert row[0] == "2030-06-15"
    assert row[1]
    assert clock.record_eod_run() == date(2030, 6, 20)
    assert (
        session.execute(text("SELECT last_eod_business_date FROM business_date")).scalar()
        == "2030-06-20"
    )


def test_view_matches_the_contract(clock: ClockService) -> None:
    before = clock.view()
    assert (before.business_date, before.last_eod_business_date, before.last_eod_run_at) == (
        date(2026, 12, 12),
        None,
        None,
    )
    clock.record_eod_run()
    after = clock.view()
    assert after.last_eod_business_date == date(2026, 12, 12)
    assert after.last_eod_run_at is not None


def test_repository_reads_back_the_singleton(clock: ClockService, session: Session) -> None:
    assert ClockRepository(session).get().business_date == date(2026, 12, 12)


def test_startup_step_initialises_the_business_date(session: Session) -> None:
    from src.config.settings import Settings
    from src.service.startup import s40_clock_init

    s40_clock_init.run(session, Settings())
    assert abs((ClockService(session).today() - date.today()).days) <= 1
    assert ClockService(session).view().last_eod_business_date is None
