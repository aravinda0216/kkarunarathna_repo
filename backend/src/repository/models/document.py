"""documents table (data-models.md section 3.12): one checklist row per required document."""

from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, Integer, Text
from sqlalchemy.orm import Mapped, mapped_column

from src.repository.base import Base
from src.types.enums import DocumentStatus

_STATUSES = ", ".join(f"'{status.value}'" for status in DocumentStatus)


class Document(Base):
    __tablename__ = "documents"
    __table_args__ = (
        CheckConstraint(f"status IN ({_STATUSES})", name="ck_documents_status"),
        CheckConstraint(
            "filename IS NULL OR length(filename) <= 255", name="ck_documents_filename"
        ),
        CheckConstraint(
            "content_type IS NULL OR content_type IN "
            "('application/pdf', 'image/jpeg', 'image/png')",
            name="ck_documents_content_type",
        ),
        CheckConstraint(
            "size_bytes IS NULL OR size_bytes BETWEEN 1 AND 10485760", name="ck_documents_size"
        ),
        CheckConstraint(
            "rejection_reason IS NULL OR length(rejection_reason) BETWEEN 1 AND 500",
            name="ck_documents_rejection_reason",
        ),
        Index("uq_documents_app_type", "application_id", "document_type", unique=True),
        Index("ix_documents_status", "status"),
    )

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    application_id: Mapped[str] = mapped_column(Text, ForeignKey("applications.id"))
    document_type: Mapped[str] = mapped_column(Text)
    label: Mapped[str] = mapped_column(Text)
    position: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(
        Text, default=DocumentStatus.PENDING.value, server_default=DocumentStatus.PENDING.value
    )
    filename: Mapped[str | None] = mapped_column(Text)
    content_type: Mapped[str | None] = mapped_column(Text)
    size_bytes: Mapped[int | None] = mapped_column(Integer)
    uploaded_at: Mapped[datetime | None] = mapped_column(DateTime)
    rejection_reason: Mapped[str | None] = mapped_column(Text)
    reviewed_by: Mapped[str | None] = mapped_column(Text, ForeignKey("users.id"))
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime)
    created_at: Mapped[datetime] = mapped_column(DateTime)
