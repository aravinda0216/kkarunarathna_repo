"""Read-only batch loads for application list views (no N+1 across a page of rows).

Kept apart from DecisionRepository, whose public surface is add() and
list_for_application() only (E5-S1 AC2); nothing here writes.
"""

from collections.abc import Collection

from sqlalchemy import select
from sqlalchemy.orm import Session

from src.repository.models.decision import Decision


class SummaryReadRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def decisions_by_application(
        self, application_ids: Collection[str]
    ) -> dict[str, list[Decision]]:
        """Decisions of many applications in one query, each list oldest first."""
        grouped: dict[str, list[Decision]] = {key: [] for key in application_ids}
        if not grouped:
            return grouped
        rows = self._session.scalars(
            select(Decision)
            .where(Decision.application_id.in_(grouped))
            .order_by(Decision.decided_at, Decision.id)
        )
        for decision in rows:
            grouped[decision.application_id].append(decision)
        return grouped
