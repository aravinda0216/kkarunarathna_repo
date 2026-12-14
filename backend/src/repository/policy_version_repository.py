"""Append-only access to policy_versions (E3-S2 AC2). Nothing rewrites a stored snapshot."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from src.repository.models.policy import PolicyVersionRow
from src.types.enums import PolicyStatus
from src.types.errors import NotFoundError


class PolicyVersionRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def add(self, row: PolicyVersionRow) -> PolicyVersionRow:
        """Insert a new version. A second ACTIVE row raises IntegrityError."""
        self._session.add(row)
        self._session.flush()
        return row

    def get(self, version: int) -> PolicyVersionRow | None:
        return self._session.get(PolicyVersionRow, version)

    def get_active(self) -> PolicyVersionRow:
        active = self._session.scalars(
            select(PolicyVersionRow).where(PolicyVersionRow.status == PolicyStatus.ACTIVE.value)
        ).one_or_none()
        if active is None:
            raise NotFoundError("No active policy version")
        return active

    def list_all(self) -> list[PolicyVersionRow]:
        return list(
            self._session.scalars(select(PolicyVersionRow).order_by(PolicyVersionRow.version))
        )

    def supersede_active_and_add(self, row: PolicyVersionRow) -> PolicyVersionRow:
        """Mark the ACTIVE version SUPERSEDED and insert `row` as the new ACTIVE one.

        Both statements run in the caller's transaction, so a failing insert leaves the
        previous version ACTIVE after rollback.
        """
        self.get_active().status = PolicyStatus.SUPERSEDED.value
        self._session.flush()
        return self.add(row)
