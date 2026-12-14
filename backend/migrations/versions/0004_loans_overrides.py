"""loans, instalments, instalment_payments, disbursements, repayments, overrides

Revision ID: 0004
Revises: 0003
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0004"
down_revision: str | None = "0003"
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
        "loans",
        sa.Column("id", sa.Text(), primary_key=True),
        sa.Column(
            "application_id",
            sa.Text(),
            sa.ForeignKey("applications.id"),
            nullable=False,
            unique=True,
        ),
        sa.Column("applicant_id", sa.Text(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("product_code", sa.Text(), nullable=False),
        sa.Column("product_name", sa.Text(), nullable=False),
        sa.Column("policy_version", sa.Integer(), nullable=False),
        sa.Column("approved_amount", sa.Numeric(14, 2), nullable=False),
        sa.Column("annual_rate", sa.Numeric(5, 2), nullable=False),
        sa.Column("tenure_months", sa.Integer(), nullable=False),
        sa.Column("emi", sa.Numeric(14, 2), nullable=False),
        sa.Column("total_interest", sa.Numeric(14, 2), nullable=False),
        sa.Column("total_payable", sa.Numeric(14, 2), nullable=False),
        sa.Column("outstanding_principal", sa.Numeric(14, 2), nullable=False),
        sa.Column("outstanding_interest", sa.Numeric(14, 2), nullable=False),
        sa.Column("dpd", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("bucket", sa.Text(), nullable=False, server_default="CURRENT"),
        sa.Column("state", sa.Text(), nullable=False),
        sa.Column("approved_on", sa.Date(), nullable=False),
        sa.Column("disbursed_on", sa.Date(), nullable=True),
        sa.Column("closed_on", sa.Date(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.CheckConstraint("approved_amount > 0", name="ck_loans_approved_amount"),
        sa.CheckConstraint("annual_rate > 0", name="ck_loans_annual_rate"),
        sa.CheckConstraint("outstanding_principal >= 0", name="ck_loans_outstanding_principal"),
        sa.CheckConstraint("outstanding_interest >= 0", name="ck_loans_outstanding_interest"),
        sa.CheckConstraint("dpd >= 0", name="ck_loans_dpd"),
        sa.CheckConstraint(
            "bucket IN ('CURRENT', 'DPD_30', 'DPD_60', 'DPD_90', 'NPA')", name="ck_loans_bucket"
        ),
        sa.CheckConstraint("state IN ('APPROVED', 'ACTIVE', 'CLOSED')", name="ck_loans_state"),
    )
    op.create_index("ix_loans_state", "loans", ["state"])
    op.create_index("ix_loans_bucket", "loans", ["bucket"])
    op.create_index("ix_loans_applicant", "loans", ["applicant_id"])
    op.create_index("ix_loans_product", "loans", ["product_code"])

    op.create_table(
        "instalments",
        sa.Column("id", sa.Text(), primary_key=True),
        sa.Column("loan_id", sa.Text(), sa.ForeignKey("loans.id"), nullable=False),
        sa.Column("instalment_no", sa.Integer(), nullable=False),
        sa.Column("due_date", sa.Date(), nullable=False),
        sa.Column("opening_balance", sa.Numeric(14, 2), nullable=False),
        sa.Column("emi", sa.Numeric(14, 2), nullable=False),
        sa.Column("principal", sa.Numeric(14, 2), nullable=False),
        sa.Column("interest", sa.Numeric(14, 2), nullable=False),
        sa.Column("closing_balance", sa.Numeric(14, 2), nullable=False),
        sa.CheckConstraint("instalment_no >= 1", name="ck_instalments_no"),
    )
    op.create_index(
        "uq_instalments_loan_no", "instalments", ["loan_id", "instalment_no"], unique=True
    )
    op.create_index("ix_instalments_loan_due", "instalments", ["loan_id", "due_date"])
    _append_only("instalments")

    op.create_table(
        "repayments",
        sa.Column("id", sa.Text(), primary_key=True),
        sa.Column("loan_id", sa.Text(), sa.ForeignKey("loans.id"), nullable=False),
        sa.Column("amount", sa.Numeric(14, 2), nullable=False),
        sa.Column("interest_allocated", sa.Numeric(14, 2), nullable=False),
        sa.Column("principal_allocated", sa.Numeric(14, 2), nullable=False),
        sa.Column("excess_to_principal", sa.Numeric(14, 2), nullable=False, server_default="0.00"),
        sa.Column("posted_by", sa.Text(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("posted_by_role", sa.Text(), nullable=False),
        sa.Column("business_date", sa.Date(), nullable=False),
        sa.Column("posted_at", sa.DateTime(), nullable=False),
        sa.CheckConstraint("amount > 0", name="ck_repayments_amount"),
    )
    op.create_index("ix_repayments_loan", "repayments", ["loan_id", "posted_at"])

    op.create_table(
        "instalment_payments",
        sa.Column("id", sa.Text(), primary_key=True),
        sa.Column("instalment_id", sa.Text(), sa.ForeignKey("instalments.id"), nullable=False),
        sa.Column("repayment_id", sa.Text(), sa.ForeignKey("repayments.id"), nullable=False),
        sa.Column("interest_paid", sa.Numeric(14, 2), nullable=False),
        sa.Column("principal_paid", sa.Numeric(14, 2), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.CheckConstraint("interest_paid >= 0", name="ck_instalment_payments_interest"),
        sa.CheckConstraint("principal_paid >= 0", name="ck_instalment_payments_principal"),
    )
    op.create_index("ix_ipy_instalment", "instalment_payments", ["instalment_id"])
    op.create_index("ix_ipy_repayment", "instalment_payments", ["repayment_id"])
    _append_only("instalment_payments")

    op.create_table(
        "disbursements",
        sa.Column("id", sa.Text(), primary_key=True),
        sa.Column("loan_id", sa.Text(), sa.ForeignKey("loans.id"), nullable=False, unique=True),
        sa.Column("released_amount", sa.Numeric(14, 2), nullable=False),
        sa.Column("funding_source", sa.Text(), nullable=False),
        sa.Column("reference", sa.Text(), nullable=False, unique=True),
        sa.Column("operator_id", sa.Text(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("business_date", sa.Date(), nullable=False),
        sa.Column("disbursed_at", sa.DateTime(), nullable=False),
        sa.CheckConstraint(
            "funding_source IN ('NEFT-STUB', 'RTGS-STUB', 'IMPS-STUB')",
            name="ck_disbursements_funding_source",
        ),
    )

    op.create_table(
        "overrides",
        sa.Column("id", sa.Text(), primary_key=True),
        sa.Column(
            "application_id",
            sa.Text(),
            sa.ForeignKey("applications.id"),
            nullable=False,
            unique=True,
        ),
        sa.Column("admin_id", sa.Text(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("original_outcome", sa.Text(), nullable=False),
        sa.Column("original_decision_id", sa.Text(), sa.ForeignKey("decisions.id"), nullable=False),
        sa.Column("reason_code", sa.Text(), nullable=False),
        sa.Column("comment", sa.Text(), nullable=False),
        sa.Column("policy_version", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("business_date", sa.Date(), nullable=False),
        sa.CheckConstraint("original_outcome = 'AUTO_REJECT'", name="ck_overrides_outcome"),
        sa.CheckConstraint("length(comment) BETWEEN 10 AND 1000", name="ck_overrides_comment"),
    )
