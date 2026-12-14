"""policy_versions table (data-models.md section 3.6): immutable snapshots, one ACTIVE."""

from datetime import datetime
from typing import Any

from sqlalchemy import JSON, CheckConstraint, DateTime, Index, Integer, Text, inspect, text
from sqlalchemy.orm import Mapped, mapped_column

from src.repository.base import AppendOnlyMixin, Base
from src.types.enums import PolicyStatus
from src.types.errors import AppendOnlyViolationError


class PolicyVersionRow(AppendOnlyMixin, Base):
    """Append-only except for the single transition status ACTIVE -> SUPERSEDED."""

    __tablename__ = "policy_versions"
    __table_args__ = (
        CheckConstraint("version >= 1", name="ck_policy_versions_version"),
        CheckConstraint("status IN ('ACTIVE', 'SUPERSEDED')", name="ck_policy_versions_status"),
        CheckConstraint("schema_version >= 1", name="ck_policy_versions_schema_version"),
        CheckConstraint(
            "length(change_note) BETWEEN 1 AND 500", name="ck_policy_versions_change_note"
        ),
        CheckConstraint(
            "source IN ('SEED', 'EDITOR', 'POLICY_MIGRATION')", name="ck_policy_versions_source"
        ),
        Index(
            "uq_policy_versions_one_active",
            "status",
            unique=True,
            sqlite_where=text("status = 'ACTIVE'"),
        ),
    )

    version: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=False)
    status: Mapped[str] = mapped_column(Text)
    schema_version: Mapped[int] = mapped_column(Integer)
    document: Mapped[dict[str, Any]] = mapped_column(JSON)
    document_sha256: Mapped[str] = mapped_column(Text)
    published_by: Mapped[str] = mapped_column(Text)
    published_at: Mapped[datetime] = mapped_column(DateTime)
    change_note: Mapped[str] = mapped_column(Text)
    source: Mapped[str] = mapped_column(Text)

    def _guard_update(self) -> None:
        """Permit exactly one change: `status` from ACTIVE to SUPERSEDED."""
        attributes = inspect(self).attrs
        changed = {attr.key for attr in attributes if attr.history.has_changes()}
        status = attributes.status.history
        only_supersede = (
            changed == {"status"}
            and [str(old) for old in status.deleted] == [PolicyStatus.ACTIVE.value]
            and [str(new) for new in status.added] == [PolicyStatus.SUPERSEDED.value]
        )
        if not only_supersede:
            raise AppendOnlyViolationError(
                "Policy versions are immutable; only ACTIVE -> SUPERSEDED is permitted"
            )
