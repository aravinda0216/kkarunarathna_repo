"""Append-only access to audit_log (E2-S2 AC2): add and read queries only."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from src.repository.models.audit import AuditLogEntry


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
    ) -> list[AuditLogEntry]:
        """Entries matching every given filter, newest first (ids are sequential)."""
        statement = select(AuditLogEntry)
        if entity is not None:
            statement = statement.where(AuditLogEntry.entity == entity)
        if actor_id is not None:
            statement = statement.where(AuditLogEntry.actor_id == actor_id)
        if action is not None:
            statement = statement.where(AuditLogEntry.action == action)
        statement = statement.order_by(AuditLogEntry.id.desc()).limit(limit).offset(offset)
        return list(self._session.scalars(statement))
