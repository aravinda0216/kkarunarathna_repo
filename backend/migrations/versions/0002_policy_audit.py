"""policy_versions (partial unique index, triggers) and audit_log (triggers)

Revision ID: 0002
Revises: 0001
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0002"
down_revision: str | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_POLICY_COLUMNS = (
    "version",
    "schema_version",
    "document",
    "document_sha256",
    "published_by",
    "published_at",
    "change_note",
    "source",
)


def _append_only(table: str) -> None:
    for event in ("update", "delete"):
        op.execute(
            f"CREATE TRIGGER trg_{table}_no_{event} BEFORE {event.upper()} ON {table} "
            "BEGIN SELECT RAISE(ABORT, 'append-only'); END"
        )


def upgrade() -> None:
    op.create_table(
        "policy_versions",
        sa.Column("version", sa.Integer(), primary_key=True),
        sa.Column("status", sa.Text(), nullable=False),
        sa.Column("schema_version", sa.Integer(), nullable=False),
        sa.Column("document", sa.JSON(), nullable=False),
        sa.Column("document_sha256", sa.Text(), nullable=False),
        sa.Column("published_by", sa.Text(), nullable=False),
        sa.Column("published_at", sa.DateTime(), nullable=False),
        sa.Column("change_note", sa.Text(), nullable=False),
        sa.Column("source", sa.Text(), nullable=False),
        sa.CheckConstraint("version >= 1", name="ck_policy_versions_version"),
        sa.CheckConstraint("status IN ('ACTIVE', 'SUPERSEDED')", name="ck_policy_versions_status"),
        sa.CheckConstraint("schema_version >= 1", name="ck_policy_versions_schema_version"),
        sa.CheckConstraint(
            "length(change_note) BETWEEN 1 AND 500", name="ck_policy_versions_change_note"
        ),
        sa.CheckConstraint(
            "source IN ('SEED', 'EDITOR', 'POLICY_MIGRATION')", name="ck_policy_versions_source"
        ),
    )
    op.create_index(
        "uq_policy_versions_one_active",
        "policy_versions",
        ["status"],
        unique=True,
        sqlite_where=sa.text("status = 'ACTIVE'"),
    )
    unchanged = " AND ".join(f"NEW.{col} IS OLD.{col}" for col in _POLICY_COLUMNS)
    op.execute(
        "CREATE TRIGGER trg_policy_versions_no_update BEFORE UPDATE ON policy_versions "
        "WHEN NOT (OLD.status = 'ACTIVE' AND NEW.status = 'SUPERSEDED' AND "
        f"{unchanged}) "
        "BEGIN SELECT RAISE(ABORT, 'append-only'); END"
    )
    op.execute(
        "CREATE TRIGGER trg_policy_versions_no_delete BEFORE DELETE ON policy_versions "
        "BEGIN SELECT RAISE(ABORT, 'append-only'); END"
    )

    op.create_table(
        "audit_log",
        sa.Column("id", sa.Text(), primary_key=True),
        sa.Column("actor_id", sa.Text(), nullable=False),
        sa.Column("actor_role", sa.Text(), nullable=True),
        sa.Column("action", sa.Text(), nullable=False),
        sa.Column("entity", sa.Text(), nullable=False),
        sa.Column("entity_id", sa.Text(), nullable=False),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column("changes", sa.JSON(), nullable=True),
        sa.Column("policy_version", sa.Integer(), nullable=True),
        sa.Column("correlation_id", sa.Text(), nullable=True),
        sa.Column("business_date", sa.Date(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.CheckConstraint(
            "action IN ('POLICY_PUBLISHED', 'APPLICATION_SUBMITTED', 'DOCUMENT_UPLOADED', "
            "'DOCUMENT_VERIFIED', 'DOCUMENT_REJECTED', 'REUPLOAD_REQUESTED', "
            "'APPLICATION_REJECTED', 'LOAN_APPROVED', 'LOAN_DISBURSED', 'REPAYMENT_POSTED', "
            "'LOAN_CLOSED', 'DECISION_OVERRIDDEN', 'BUSINESS_DATE_ADVANCED', 'EOD_RUN', "
            "'SIGNED_IN')",
            name="ck_audit_log_action",
        ),
        sa.CheckConstraint("length(summary) <= 1000", name="ck_audit_log_summary"),
    )
    op.create_index("ix_audit_created", "audit_log", [sa.text("created_at DESC")])
    op.create_index("ix_audit_action", "audit_log", ["action"])
    op.create_index("ix_audit_entity", "audit_log", ["entity", "entity_id"])
    op.create_index("ix_audit_actor", "audit_log", ["actor_id"])
    _append_only("audit_log")
