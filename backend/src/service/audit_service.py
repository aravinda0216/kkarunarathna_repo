"""Audit trail (E2-S2): PII-free, append-only entries stamped with business date and request id."""

import json
from datetime import date
from typing import Any

from sqlalchemy.orm import Session

from src.config.context import get_correlation_id
from src.config.masking import mask_pii
from src.repository.audit_log_repository import AuditLogCounter, AuditLogRepository
from src.repository.ids import IdSequenceRepository
from src.repository.models.audit import AuditLogEntry
from src.repository.user_repository import UserRepository
from src.service.clock_service import ClockService
from src.types.enums import AuditAction, Role
from src.types.views.audit_views import AuditEntryView

MAX_SUMMARY_LENGTH = 1000
_AUDIT_PREFIX = "AUD"


def _masked_changes(changes: dict[str, Any] | None) -> dict[str, Any] | None:
    """PII-masked, JSON-safe copy of the before/after payload."""
    if changes is None:
        return None
    masked = mask_pii(changes)
    safe: dict[str, Any] = json.loads(json.dumps(masked, default=str, allow_nan=False))
    return safe


class AuditService:
    def __init__(self, session: Session) -> None:
        self._repository = AuditLogRepository(session)
        self._counter = AuditLogCounter(session)
        self._users = UserRepository(session)
        self._ids = IdSequenceRepository(session)
        self._clock = ClockService(session)

    def record(
        self,
        actor_id: str,
        role: Role | str | None,
        action: AuditAction | str,
        entity: str,
        entity_id: str,
        summary: str,
        policy_version: int | None,
        changes: dict[str, Any] | None = None,
    ) -> AuditLogEntry:
        """Persist one audit entry. Summary and changes are masked before storage."""
        entry = AuditLogEntry(
            id=self._ids.next_id(_AUDIT_PREFIX),
            actor_id=actor_id,
            actor_role=None if role is None else Role(role).value,
            action=AuditAction(action).value,
            entity=entity,
            entity_id=entity_id,
            summary=mask_pii(summary)[:MAX_SUMMARY_LENGTH],
            changes=_masked_changes(changes),
            policy_version=policy_version,
            correlation_id=get_correlation_id(),
            business_date=self._clock.today(),
            created_at=self._clock.now_utc(),
        )
        return self._repository.add(entry)

    def query(
        self,
        entity: str | None = None,
        actor_id: str | None = None,
        action: AuditAction | str | None = None,
        limit: int = 50,
        offset: int = 0,
        from_date: date | None = None,
        to_date: date | None = None,
        *,
        entity_id: str | None = None,
    ) -> list[AuditEntryView]:
        """Entries newest first, filtered by entity, actor, action and inclusive date range."""
        entries = self._repository.query(
            entity=entity,
            actor_id=actor_id,
            action=None if action is None else AuditAction(action).value,
            limit=limit,
            offset=offset,
            from_date=from_date,
            to_date=to_date,
            entity_id=entity_id,
        )
        names = self._users.display_names({entry.actor_id for entry in entries})
        return [
            AuditEntryView(
                id=entry.id,
                created_at=entry.created_at,
                business_date=entry.business_date,
                actor_id=entry.actor_id,
                actor_name=names.get(entry.actor_id),
                actor_role=None if entry.actor_role is None else Role(entry.actor_role),
                action=AuditAction(entry.action),
                entity=entry.entity,
                entity_id=entry.entity_id,
                summary=entry.summary,
                changes=entry.changes,
                policy_version=entry.policy_version,
                correlation_id=entry.correlation_id,
            )
            for entry in entries
        ]

    def count(
        self,
        entity: str | None = None,
        actor_id: str | None = None,
        action: AuditAction | str | None = None,
        from_date: date | None = None,
        to_date: date | None = None,
        *,
        entity_id: str | None = None,
    ) -> int:
        """How many entries match the same filters as `query`, ignoring paging."""
        return self._counter.count(
            entity=entity,
            actor_id=actor_id,
            action=None if action is None else AuditAction(action).value,
            from_date=from_date,
            to_date=to_date,
            entity_id=entity_id,
        )
