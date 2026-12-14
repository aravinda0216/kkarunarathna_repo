"""The simulated business-date clock and the ONLY module allowed to read the wall clock.

Everything else asks this service: business logic uses `today()`, and the `*_at` timestamps
written by repositories are supplied by callers from `now_utc()` (system-design 3.2).
"""

from datetime import UTC, date, datetime, timedelta

from sqlalchemy.orm import Session

from src.repository.clock_repository import ClockRepository
from src.types.errors import ValidationError
from src.types.views.clock_views import BusinessDateView

MIN_ADVANCE_DAYS = 1
MAX_ADVANCE_DAYS = 366


class ClockService:
    def __init__(self, session: Session) -> None:
        self._repository = ClockRepository(session)

    @staticmethod
    def now_utc() -> datetime:
        """Wall-clock instant as naive UTC (the storage convention for `*_at` columns)."""
        return datetime.now(UTC).replace(tzinfo=None)

    def initialise(self, business_date: date | None = None) -> date:
        """Set the business date (default: the real current date) and clear the last EOD run."""
        chosen = business_date if business_date is not None else date.today()
        self._repository.initialise(chosen, self.now_utc())
        return chosen

    def today(self) -> date:
        return self._repository.get().business_date

    def advance(self, days: int) -> date:
        """Move the business date forward by 1..366 days and return the new date."""
        if (
            not isinstance(days, int)
            or isinstance(days, bool)
            or not MIN_ADVANCE_DAYS <= days <= MAX_ADVANCE_DAYS
        ):
            raise ValidationError(
                f"days must be a whole number from {MIN_ADVANCE_DAYS} to {MAX_ADVANCE_DAYS}"
            )
        target = self.today() + timedelta(days=days)
        self._repository.move_to(target, self.now_utc())
        return target

    def record_eod_run(self) -> date:
        """Stamp the current business date as the last end-of-day run."""
        row = self._repository.stamp_eod(self.now_utc())
        return row.business_date

    def view(self) -> BusinessDateView:
        return BusinessDateView.model_validate(self._repository.get())
