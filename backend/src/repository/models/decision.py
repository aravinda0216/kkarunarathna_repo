"""decisions table (data-models.md section 3.11): append-only."""

from datetime import date, datetime

from sqlalchemy import JSON, CheckConstraint, Date, DateTime, ForeignKey, Index, Integer, Text
from sqlalchemy.orm import Mapped, mapped_column

from src.repository.base import AppendOnlyMixin, Base
from src.types.enums import DecisionOutcome

_OUTCOMES = ", ".join(f"'{outcome.value}'" for outcome in DecisionOutcome)


class Decision(AppendOnlyMixin, Base):
    __tablename__ = "decisions"
    __table_args__ = (
        CheckConstraint(f"outcome IN ({_OUTCOMES})", name="ck_decisions_outcome"),
        Index("ix_decisions_application", "application_id", "decided_at"),
    )

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    application_id: Mapped[str] = mapped_column(Text, ForeignKey("applications.id"))
    outcome: Mapped[str] = mapped_column(Text)
    reason_codes: Mapped[list[str]] = mapped_column(JSON)
    policy_version: Mapped[int] = mapped_column(Integer, ForeignKey("policy_versions.version"))
    decided_by: Mapped[str] = mapped_column(Text)
    decided_by_role: Mapped[str | None] = mapped_column(Text)
    comment: Mapped[str | None] = mapped_column(Text)
    decided_at: Mapped[datetime] = mapped_column(DateTime)
    business_date: Mapped[date] = mapped_column(Date)
