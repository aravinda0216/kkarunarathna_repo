"""applications, application_state_history, bureau_reports, credit_scores, decisions, documents

Revision ID: 0003
Revises: 0002
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0003"
down_revision: str | None = "0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _append_only(table: str) -> None:
    for event in ("update", "delete"):
        op.execute(
            f"CREATE TRIGGER trg_{table}_no_{event} BEFORE {event.upper()} ON {table} "
            "BEGIN SELECT RAISE(ABORT, 'append-only'); END"
        )


def upgrade() -> None:
    op.create_table(
        "applications",
        sa.Column("id", sa.Text(), primary_key=True),
        sa.Column("applicant_id", sa.Text(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("product_code", sa.Text(), nullable=False),
        sa.Column("product_name", sa.Text(), nullable=False),
        sa.Column(
            "policy_version", sa.Integer(), sa.ForeignKey("policy_versions.version"), nullable=False
        ),
        sa.Column("amount", sa.Numeric(14, 2), nullable=False),
        sa.Column("tenure_months", sa.Integer(), nullable=False),
        sa.Column("declared_monthly_income", sa.Numeric(14, 2), nullable=False),
        sa.Column("date_of_birth", sa.Date(), nullable=False),
        sa.Column("age_at_submission", sa.Integer(), nullable=False),
        sa.Column("pan_masked", sa.Text(), nullable=False),
        sa.Column("aadhaar_masked", sa.Text(), nullable=False),
        sa.Column("pan_sha256", sa.Text(), nullable=False),
        sa.Column("state", sa.Text(), nullable=False),
        sa.Column("resume_state", sa.Text(), nullable=True),
        sa.Column("submitted_business_date", sa.Date(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.CheckConstraint("amount > 0", name="ck_applications_amount"),
        sa.CheckConstraint("tenure_months BETWEEN 1 AND 600", name="ck_applications_tenure"),
        sa.CheckConstraint("declared_monthly_income > 0", name="ck_applications_income"),
        sa.CheckConstraint(
            "state IN ('SUBMITTED', 'SCORED', 'AUTO_APPROVED', 'AUTO_REJECTED', 'MANUAL_REVIEW', "
            "'OVERRIDDEN', 'DOCS_PENDING', 'DOCS_VERIFIED', 'APPROVED', 'REJECTED', 'DISBURSED', "
            "'ACTIVE', 'CLOSED')",
            name="ck_applications_state",
        ),
        sa.CheckConstraint(
            "resume_state IS NULL OR resume_state IN ('AUTO_APPROVED', 'MANUAL_REVIEW', "
            "'OVERRIDDEN')",
            name="ck_applications_resume_state",
        ),
    )
    op.create_index(
        "ix_applications_applicant_created", "applications", ["applicant_id", "created_at"]
    )
    op.create_index("ix_applications_state_created", "applications", ["state", "created_at"])
    op.create_index("ix_applications_product", "applications", ["product_code"])

    op.create_table(
        "application_state_history",
        sa.Column("id", sa.Text(), primary_key=True),
        sa.Column("application_id", sa.Text(), sa.ForeignKey("applications.id"), nullable=False),
        sa.Column("from_state", sa.Text(), nullable=True),
        sa.Column("to_state", sa.Text(), nullable=False),
        sa.Column("actor_id", sa.Text(), nullable=False),
        sa.Column("business_date", sa.Date(), nullable=False),
        sa.Column("changed_at", sa.DateTime(), nullable=False),
    )
    op.create_index(
        "ix_ash_application", "application_state_history", ["application_id", "changed_at"]
    )
    _append_only("application_state_history")

    op.create_table(
        "bureau_reports",
        sa.Column("id", sa.Text(), primary_key=True),
        sa.Column(
            "application_id",
            sa.Text(),
            sa.ForeignKey("applications.id"),
            nullable=False,
            unique=True,
        ),
        sa.Column("prior_default", sa.Boolean(), nullable=False),
        sa.Column("recent_delinquency", sa.Boolean(), nullable=False),
        sa.Column("high_existing_emi", sa.Boolean(), nullable=False),
        sa.Column("source", sa.Text(), nullable=False, server_default="BUREAU_STUB"),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )

    op.create_table(
        "credit_scores",
        sa.Column("id", sa.Text(), primary_key=True),
        sa.Column(
            "application_id",
            sa.Text(),
            sa.ForeignKey("applications.id"),
            nullable=False,
            unique=True,
        ),
        sa.Column("score", sa.Integer(), nullable=False),
        sa.Column("inputs", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.CheckConstraint("score BETWEEN 300 AND 900", name="ck_credit_scores_score"),
    )

    op.create_table(
        "decisions",
        sa.Column("id", sa.Text(), primary_key=True),
        sa.Column("application_id", sa.Text(), sa.ForeignKey("applications.id"), nullable=False),
        sa.Column("outcome", sa.Text(), nullable=False),
        sa.Column("reason_codes", sa.JSON(), nullable=False),
        sa.Column(
            "policy_version", sa.Integer(), sa.ForeignKey("policy_versions.version"), nullable=False
        ),
        sa.Column("decided_by", sa.Text(), nullable=False),
        sa.Column("decided_by_role", sa.Text(), nullable=True),
        sa.Column("comment", sa.Text(), nullable=True),
        sa.Column("decided_at", sa.DateTime(), nullable=False),
        sa.Column("business_date", sa.Date(), nullable=False),
        sa.CheckConstraint(
            "outcome IN ('AUTO_APPROVE', 'AUTO_REJECT', 'MANUAL_REVIEW', 'APPROVE', 'REJECT', "
            "'OVERRIDE')",
            name="ck_decisions_outcome",
        ),
    )
    op.create_index("ix_decisions_application", "decisions", ["application_id", "decided_at"])
    _append_only("decisions")

    op.create_table(
        "documents",
        sa.Column("id", sa.Text(), primary_key=True),
        sa.Column("application_id", sa.Text(), sa.ForeignKey("applications.id"), nullable=False),
        sa.Column("document_type", sa.Text(), nullable=False),
        sa.Column("label", sa.Text(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("status", sa.Text(), nullable=False, server_default="PENDING"),
        sa.Column("filename", sa.Text(), nullable=True),
        sa.Column("content_type", sa.Text(), nullable=True),
        sa.Column("size_bytes", sa.Integer(), nullable=True),
        sa.Column("uploaded_at", sa.DateTime(), nullable=True),
        sa.Column("rejection_reason", sa.Text(), nullable=True),
        sa.Column("reviewed_by", sa.Text(), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.CheckConstraint(
            "status IN ('PENDING', 'UPLOADED', 'VERIFIED', 'REJECTED')", name="ck_documents_status"
        ),
        sa.CheckConstraint(
            "filename IS NULL OR length(filename) <= 255", name="ck_documents_filename"
        ),
        sa.CheckConstraint(
            "content_type IS NULL OR content_type IN "
            "('application/pdf', 'image/jpeg', 'image/png')",
            name="ck_documents_content_type",
        ),
        sa.CheckConstraint(
            "size_bytes IS NULL OR size_bytes BETWEEN 1 AND 10485760", name="ck_documents_size"
        ),
        sa.CheckConstraint(
            "rejection_reason IS NULL OR length(rejection_reason) BETWEEN 1 AND 500",
            name="ck_documents_rejection_reason",
        ),
    )
    op.create_index(
        "uq_documents_app_type", "documents", ["application_id", "document_type"], unique=True
    )
    op.create_index("ix_documents_status", "documents", ["status"])
