"""applications and their intake records (data-models.md sections 3.7-3.10, 3.13)."""

from datetime import date, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column

from src.repository.base import AppendOnlyMixin, Base, MoneyColumn
from src.types.enums import ApplicationState

_STATES = ", ".join(f"'{state.value}'" for state in ApplicationState)


class Application(Base):
    """A loan application, pinned to the policy version in force at submission (BR-16)."""

    __tablename__ = "applications"
    __table_args__ = (
        CheckConstraint("amount > 0", name="ck_applications_amount"),
        CheckConstraint("tenure_months BETWEEN 1 AND 600", name="ck_applications_tenure"),
        CheckConstraint("declared_monthly_income > 0", name="ck_applications_income"),
        CheckConstraint(f"state IN ({_STATES})", name="ck_applications_state"),
        CheckConstraint(
            "resume_state IS NULL OR resume_state IN ('AUTO_APPROVED', 'MANUAL_REVIEW', "
            "'OVERRIDDEN')",
            name="ck_applications_resume_state",
        ),
        Index("ix_applications_applicant_created", "applicant_id", "created_at"),
        Index("ix_applications_state_created", "state", "created_at"),
        Index("ix_applications_product", "product_code"),
    )

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    applicant_id: Mapped[str] = mapped_column(Text, ForeignKey("users.id"))
    product_code: Mapped[str] = mapped_column(Text)
    product_name: Mapped[str] = mapped_column(Text)
    policy_version: Mapped[int] = mapped_column(Integer, ForeignKey("policy_versions.version"))
    amount: Mapped[Decimal] = mapped_column(MoneyColumn)
    tenure_months: Mapped[int] = mapped_column(Integer)
    declared_monthly_income: Mapped[Decimal] = mapped_column(MoneyColumn)
    date_of_birth: Mapped[date] = mapped_column(Date)
    age_at_submission: Mapped[int] = mapped_column(Integer)
    pan_masked: Mapped[str] = mapped_column(Text)
    aadhaar_masked: Mapped[str] = mapped_column(Text)
    pan_sha256: Mapped[str] = mapped_column(Text)
    state: Mapped[str] = mapped_column(Text)
    resume_state: Mapped[str | None] = mapped_column(Text)
    submitted_business_date: Mapped[date] = mapped_column(Date)
    created_at: Mapped[datetime] = mapped_column(DateTime)
    updated_at: Mapped[datetime] = mapped_column(DateTime)


class ApplicationStateHistory(AppendOnlyMixin, Base):
    """One row per state transition; feeds the Track timeline."""

    __tablename__ = "application_state_history"
    __table_args__ = (Index("ix_ash_application", "application_id", "changed_at"),)

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    application_id: Mapped[str] = mapped_column(Text, ForeignKey("applications.id"))
    from_state: Mapped[str | None] = mapped_column(Text)
    to_state: Mapped[str] = mapped_column(Text)
    actor_id: Mapped[str] = mapped_column(Text)
    business_date: Mapped[date] = mapped_column(Date)
    changed_at: Mapped[datetime] = mapped_column(DateTime)


class BureauReport(Base):
    __tablename__ = "bureau_reports"

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    application_id: Mapped[str] = mapped_column(Text, ForeignKey("applications.id"), unique=True)
    prior_default: Mapped[bool] = mapped_column(Boolean)
    recent_delinquency: Mapped[bool] = mapped_column(Boolean)
    high_existing_emi: Mapped[bool] = mapped_column(Boolean)
    source: Mapped[str] = mapped_column(Text, default="BUREAU_STUB", server_default="BUREAU_STUB")
    created_at: Mapped[datetime] = mapped_column(DateTime)


class CreditScore(Base):
    __tablename__ = "credit_scores"
    __table_args__ = (CheckConstraint("score BETWEEN 300 AND 900", name="ck_credit_scores_score"),)

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    application_id: Mapped[str] = mapped_column(Text, ForeignKey("applications.id"), unique=True)
    score: Mapped[int] = mapped_column(Integer)
    inputs: Mapped[dict[str, Any]] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime)


class Override(Base):
    """An admin override of an AUTO_REJECT; one per application."""

    __tablename__ = "overrides"
    __table_args__ = (
        CheckConstraint("original_outcome = 'AUTO_REJECT'", name="ck_overrides_outcome"),
        CheckConstraint("length(comment) BETWEEN 10 AND 1000", name="ck_overrides_comment"),
    )

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    application_id: Mapped[str] = mapped_column(Text, ForeignKey("applications.id"), unique=True)
    admin_id: Mapped[str] = mapped_column(Text, ForeignKey("users.id"))
    original_outcome: Mapped[str] = mapped_column(Text)
    original_decision_id: Mapped[str] = mapped_column(Text, ForeignKey("decisions.id"))
    reason_code: Mapped[str] = mapped_column(Text)
    comment: Mapped[str] = mapped_column(Text)
    policy_version: Mapped[int] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime)
    business_date: Mapped[date] = mapped_column(Date)
