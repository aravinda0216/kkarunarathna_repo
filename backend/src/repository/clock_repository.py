"""Persistence of the business_date singleton row (E2-S3)."""

from datetime import date, datetime

from sqlalchemy.orm import Session

from src.repository.models.clock import BusinessDateRow
from src.types.errors import NotFoundError

_SINGLETON_ID = 1


class ClockRepository:
    """Reads and writes the one business_date row. Timestamps come from the caller."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def get(self) -> BusinessDateRow:
        row = self._session.get(BusinessDateRow, _SINGLETON_ID)
        if row is None:
            raise NotFoundError("Business date has not been initialised")
        return row

    def initialise(self, business_date: date, updated_at: datetime) -> BusinessDateRow:
        """Create or reset the singleton: last EOD fields are cleared."""
        row = self._session.get(BusinessDateRow, _SINGLETON_ID)
        if row is None:
            row = BusinessDateRow(id=_SINGLETON_ID)
            self._session.add(row)
        row.business_date = business_date
        row.last_eod_business_date = None
        row.last_eod_run_at = None
        row.updated_at = updated_at
        self._session.flush()
        return row

    def move_to(self, business_date: date, updated_at: datetime) -> BusinessDateRow:
        row = self.get()
        row.business_date = business_date
        row.updated_at = updated_at
        self._session.flush()
        return row

    def stamp_eod(self, run_at: datetime) -> BusinessDateRow:
        """Record that EOD ran for the current business date."""
        row = self.get()
        row.last_eod_business_date = row.business_date
        row.last_eod_run_at = run_at
        row.updated_at = run_at
        self._session.flush()
        return row
