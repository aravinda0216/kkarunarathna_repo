"""users, applicant_profiles, session_tokens, business_date, id_sequences

Revision ID: 0001
Revises:
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0001"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.Text(), primary_key=True),
        sa.Column("display_name", sa.Text(), nullable=False),
        sa.Column("role", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.CheckConstraint("length(display_name) BETWEEN 1 AND 80", name="ck_users_display_name"),
        sa.CheckConstraint(
            "role IN ('APPLICANT', 'POLICY_MANAGER', 'UNDERWRITER', 'OPERATIONS', 'ADMIN')",
            name="ck_users_role",
        ),
    )
    op.create_index("ix_users_role", "users", ["role"])

    op.create_table(
        "applicant_profiles",
        sa.Column("user_id", sa.Text(), sa.ForeignKey("users.id"), primary_key=True),
        sa.Column("full_name", sa.Text(), nullable=False),
        sa.Column("date_of_birth", sa.Date(), nullable=False),
        sa.Column("pan", sa.Text(), nullable=False),
        sa.Column("aadhaar", sa.Text(), nullable=False),
        sa.Column("declared_monthly_income", sa.Numeric(14, 2), nullable=False),
        sa.CheckConstraint("length(aadhaar) = 12", name="ck_applicant_profiles_aadhaar"),
        sa.CheckConstraint("declared_monthly_income > 0", name="ck_applicant_profiles_income"),
    )

    op.create_table(
        "session_tokens",
        sa.Column("token_hash", sa.Text(), primary_key=True),
        sa.Column("user_id", sa.Text(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("issued_at", sa.DateTime(), nullable=False),
        sa.Column("revoked_at", sa.DateTime(), nullable=True),
    )
    op.create_index("ix_session_tokens_user", "session_tokens", ["user_id"])

    op.create_table(
        "business_date",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("business_date", sa.Date(), nullable=False),
        sa.Column("last_eod_business_date", sa.Date(), nullable=True),
        sa.Column("last_eod_run_at", sa.DateTime(), nullable=True),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.CheckConstraint("id = 1", name="ck_business_date_singleton"),
    )

    op.create_table(
        "id_sequences",
        sa.Column("prefix", sa.Text(), primary_key=True),
        sa.Column("next_value", sa.Integer(), nullable=False),
        sa.CheckConstraint("next_value >= 1", name="ck_id_sequences_next_value"),
    )
