"""audit_log table (data-models.md section 3.19). Append-only at ORM and trigger level."""

from datetime import date, datetime
from typing import Any

from sqlalchemy import JSON, CheckConstraint, Date, DateTime, Index, Integer, Text
from sqlalchemy.orm import Mapped, mapped_column

from src.repository.base import AppendOnlyMixin, Base
from src.types.enums import AuditAction

_ACTIONS = ", ".join(f"'{action.value}'" for action in AuditAction)


class AuditLogEntry(AppendOnlyMixin, Base):
    __tablename__ = "audit_log"
    __table_args__ = (
        CheckConstraint(f"action IN ({_ACTIONS})", name="ck_audit_log_action"),
        CheckConstraint("length(summary) <= 1000", name="ck_audit_log_summary"),
        Index("ix_audit_action", "action"),
        Index("ix_audit_entity", "entity", "entity_id"),
        Index("ix_audit_actor", "actor_id"),
    )

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    actor_id: Mapped[str] = mapped_column(Text)
    actor_role: Mapped[str | None] = mapped_column(Text)
    action: Mapped[str] = mapped_column(Text)
    entity: Mapped[str] = mapped_column(Text)
    entity_id: Mapped[str] = mapped_column(Text)
    summary: Mapped[str] = mapped_column(Text)
    changes: Mapped[dict[str, Any] | None] = mapped_column(JSON(none_as_null=True))
    policy_version: Mapped[int | None] = mapped_column(Integer)
    correlation_id: Mapped[str | None] = mapped_column(Text)
    business_date: Mapped[date] = mapped_column(Date)
    created_at: Mapped[datetime] = mapped_column(DateTime)


Index("ix_audit_created", AuditLogEntry.created_at.desc())
