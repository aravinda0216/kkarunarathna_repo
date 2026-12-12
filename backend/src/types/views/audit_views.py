"""AuditEntryView (api-contracts.schema.json)."""

from datetime import date, datetime
from typing import Any

from pydantic import BaseModel, ConfigDict

from src.types.enums import AuditAction, Role


class AuditEntryView(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: str
    created_at: datetime
    business_date: date
    actor_id: str
    actor_name: str | None
    actor_role: Role | None
    action: AuditAction
    entity: str
    entity_id: str
    summary: str
    changes: dict[str, Any] | None
    policy_version: int | None
    correlation_id: str | None
