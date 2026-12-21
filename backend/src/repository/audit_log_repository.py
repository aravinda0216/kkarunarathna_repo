"""Append-only access to audit_log (E2-S2 AC2): add and read queries only."""

from datetime import date

from sqlalchemy import ColumnElement, func, select
from sqlalchemy.orm import Session

from src.repository.models.audit import AuditLogEntry


def _conditions(
    entity: str | None,
    actor_id: str | None,
    action: str | None,
    from_date: date | None,
    to_date: date | None,
    entity_id: str | None = None,
) -> list[ColumnElement[bool]]:
    """One condition per filter given; the date range is inclusive on business_date."""
    conditions: list[ColumnElement[bool]] = []
    if entity is not None:
        conditions.append(AuditLogEntry.entity == entity)
    if entity_id is not None:
        conditions.append(AuditLogEntry.entity_id == entity_id)
    if actor_id is not None:
        conditions.append(AuditLogEntry.actor_id == actor_id)
    if action is not None:
        conditions.append(AuditLogEntry.action == action)
    if from_date is not None:
        conditions.append(AuditLogEntry.business_date >= from_date)
    if to_date is not None:
        conditions.append(AuditLogEntry.business_date <= to_date)
    return conditions


class AuditLogRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def add(self, entry: AuditLogEntry) -> AuditLogEntry:
        self._session.add(entry)
        self._session.flush()
        return entry

    def query(
        self,
        entity: str | None = None,
        actor_id: str | None = None,
        action: str | None = None,
        limit: int = 50,
        offset: int = 0,
        from_date: date | None = None,
        to_date: date | None = None,
        *,
        entity_id: str | None = None,
    ) -> list[AuditLogEntry]:
        """Entries matching every given filter, newest first (ids are sequential)."""
        statement = (
            select(AuditLogEntry)
            .where(*_conditions(entity, actor_id, action, from_date, to_date, entity_id))
            .order_by(AuditLogEntry.id.desc())
            .limit(limit)
            .offset(offset)
        )
        return list(self._session.scalars(statement))


class AuditLogCounter:
    """Read-only totals over audit_log (kept apart so AuditLogRepository stays add + query)."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def count(
        self,
        entity: str | None = None,
        actor_id: str | None = None,
        action: str | None = None,
        from_date: date | None = None,
        to_date: date | None = None,
        *,
        entity_id: str | None = None,
    ) -> int:
        """How many entries match the filters, ignoring paging."""
        statement = (
            select(func.count())
            .select_from(AuditLogEntry)
            .where(*_conditions(entity, actor_id, action, from_date, to_date, entity_id))
        )
        return int(self._session.execute(statement).scalar_one())
