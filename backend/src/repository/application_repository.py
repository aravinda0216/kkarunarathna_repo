"""Applications and their append-only state history (E5-S1 AC1, AC3)."""

import builtins
from collections.abc import Collection

from sqlalchemy import select
from sqlalchemy.orm import Session

from src.repository.models.application import Application, ApplicationStateHistory


class ApplicationRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def add(self, application: Application) -> Application:
        self._session.add(application)
        self._session.flush()
        return application

    def get(self, application_id: str) -> Application | None:
        return self._session.get(Application, application_id)

    def list(
        self,
        applicant_id: str | None = None,
        states: Collection[str] | None = None,
        product_code: str | None = None,
        *,
        oldest_first: bool = False,
    ) -> list[Application]:
        """Applications matching every filter given, newest first unless `oldest_first`."""
        statement = select(Application)
        if applicant_id is not None:
            statement = statement.where(Application.applicant_id == applicant_id)
        if states is not None:
            statement = statement.where(Application.state.in_([str(state) for state in states]))
        if product_code is not None:
            statement = statement.where(Application.product_code == product_code)
        if oldest_first:
            statement = statement.order_by(Application.created_at.asc(), Application.id.asc())
        else:
            statement = statement.order_by(Application.created_at.desc(), Application.id.desc())
        return list(self._session.scalars(statement))

    def add_history(self, entry: ApplicationStateHistory) -> ApplicationStateHistory:
        self._session.add(entry)
        self._session.flush()
        return entry

    def list_history(self, application_id: str) -> builtins.list[ApplicationStateHistory]:
        """State transitions of one application, oldest first."""
        return list(
            self._session.scalars(
                select(ApplicationStateHistory)
                .where(ApplicationStateHistory.application_id == application_id)
                .order_by(ApplicationStateHistory.id)
            )
        )
