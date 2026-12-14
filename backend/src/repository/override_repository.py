"""Admin overrides of automatic rejections: insert-only, one per application."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from src.repository.models.application import Override


class OverrideRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def add(self, override: Override) -> Override:
        self._session.add(override)
        self._session.flush()
        return override

    def get_for_application(self, application_id: str) -> Override | None:
        return self._session.scalars(
            select(Override).where(Override.application_id == application_id)
        ).one_or_none()
