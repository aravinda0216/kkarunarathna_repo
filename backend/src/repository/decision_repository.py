"""Append-only access to decisions (E5-S1 AC2): add and list_for_application only."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from src.repository.models.decision import Decision


class DecisionRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def add(self, decision: Decision) -> Decision:
        self._session.add(decision)
        self._session.flush()
        return decision

    def list_for_application(self, application_id: str) -> list[Decision]:
        """Decisions of one application, oldest first (ids break timestamp ties)."""
        return list(
            self._session.scalars(
                select(Decision)
                .where(Decision.application_id == application_id)
                .order_by(Decision.decided_at, Decision.id)
            )
        )
