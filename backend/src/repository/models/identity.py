"""users, applicant_profiles, session_tokens (data-models.md sections 3.1-3.3)."""

from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import CheckConstraint, Date, DateTime, ForeignKey, Index, Text
from sqlalchemy.orm import Mapped, mapped_column

from src.config.masking import mask_aadhaar, mask_pan
from src.repository.base import Base, MoneyColumn

_UNKNOWN_PAN = "XXXXXXXXXX"
_UNKNOWN_AADHAAR = "XXXX XXXX XXXX"


class User(Base):
    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint("length(display_name) BETWEEN 1 AND 80", name="ck_users_display_name"),
        CheckConstraint(
            "role IN ('APPLICANT', 'POLICY_MANAGER', 'UNDERWRITER', 'OPERATIONS', 'ADMIN')",
            name="ck_users_role",
        ),
        Index("ix_users_role", "role"),
    )

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    display_name: Mapped[str] = mapped_column(Text)
    role: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime)


class ApplicantProfile(Base):
    """Synthetic PII holder. Every text form shows PAN and Aadhaar masked only (E2-S1 AC4)."""

    __tablename__ = "applicant_profiles"
    __table_args__ = (
        CheckConstraint("length(aadhaar) = 12", name="ck_applicant_profiles_aadhaar"),
        CheckConstraint("declared_monthly_income > 0", name="ck_applicant_profiles_income"),
    )

    user_id: Mapped[str] = mapped_column(Text, ForeignKey("users.id"), primary_key=True)
    full_name: Mapped[str] = mapped_column(Text)
    date_of_birth: Mapped[date] = mapped_column(Date)
    pan: Mapped[str] = mapped_column(Text)
    aadhaar: Mapped[str] = mapped_column(Text)
    declared_monthly_income: Mapped[Decimal] = mapped_column(MoneyColumn)

    @property
    def pan_masked(self) -> str:
        try:
            return mask_pan(self.pan)
        except ValueError:
            return _UNKNOWN_PAN

    @property
    def aadhaar_masked(self) -> str:
        try:
            return mask_aadhaar(self.aadhaar)
        except ValueError:
            return _UNKNOWN_AADHAAR

    def __repr__(self) -> str:
        return (
            f"ApplicantProfile(user_id={self.user_id!r}, full_name={self.full_name!r}, "
            f"pan_masked={self.pan_masked!r}, aadhaar_masked={self.aadhaar_masked!r})"
        )

    __str__ = __repr__


class SessionToken(Base):
    """Opaque session token: only the SHA-256 hash of the token is stored."""

    __tablename__ = "session_tokens"
    __table_args__ = (Index("ix_session_tokens_user", "user_id"),)

    token_hash: Mapped[str] = mapped_column(Text, primary_key=True)
    user_id: Mapped[str] = mapped_column(Text, ForeignKey("users.id"))
    issued_at: Mapped[datetime] = mapped_column(DateTime)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime)
    last_seen_at: Mapped[datetime | None] = mapped_column(DateTime)
