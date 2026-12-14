"""loans, instalments, instalment_payments, disbursements, repayments (data-models 3.14-3.18)."""

from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column

from src.repository.base import AppendOnlyMixin, Base, MoneyColumn
from src.types.enums import Bucket, FundingSource, LoanState

_BUCKETS = ", ".join(f"'{bucket.value}'" for bucket in Bucket)
_LOAN_STATES = ", ".join(f"'{state.value}'" for state in LoanState)
_FUNDING_SOURCES = ", ".join(f"'{source.value}'" for source in FundingSource)


class Loan(Base):
    """A loan with mutable balances, bucket and state; its schedule is append-only."""

    __tablename__ = "loans"
    __table_args__ = (
        CheckConstraint("approved_amount > 0", name="ck_loans_approved_amount"),
        CheckConstraint("annual_rate > 0", name="ck_loans_annual_rate"),
        CheckConstraint("outstanding_principal >= 0", name="ck_loans_outstanding_principal"),
        CheckConstraint("outstanding_interest >= 0", name="ck_loans_outstanding_interest"),
        CheckConstraint("dpd >= 0", name="ck_loans_dpd"),
        CheckConstraint(f"bucket IN ({_BUCKETS})", name="ck_loans_bucket"),
        CheckConstraint(f"state IN ({_LOAN_STATES})", name="ck_loans_state"),
        Index("ix_loans_state", "state"),
        Index("ix_loans_bucket", "bucket"),
        Index("ix_loans_applicant", "applicant_id"),
        Index("ix_loans_product", "product_code"),
    )

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    application_id: Mapped[str] = mapped_column(Text, ForeignKey("applications.id"), unique=True)
    applicant_id: Mapped[str] = mapped_column(Text, ForeignKey("users.id"))
    product_code: Mapped[str] = mapped_column(Text)
    product_name: Mapped[str] = mapped_column(Text)
    policy_version: Mapped[int] = mapped_column(Integer)
    approved_amount: Mapped[Decimal] = mapped_column(MoneyColumn)
    annual_rate: Mapped[Decimal] = mapped_column(Numeric(5, 2))
    tenure_months: Mapped[int] = mapped_column(Integer)
    emi: Mapped[Decimal] = mapped_column(MoneyColumn)
    total_interest: Mapped[Decimal] = mapped_column(MoneyColumn)
    total_payable: Mapped[Decimal] = mapped_column(MoneyColumn)
    outstanding_principal: Mapped[Decimal] = mapped_column(MoneyColumn)
    outstanding_interest: Mapped[Decimal] = mapped_column(MoneyColumn)
    dpd: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    bucket: Mapped[str] = mapped_column(
        Text, default=Bucket.CURRENT.value, server_default=Bucket.CURRENT.value
    )
    state: Mapped[str] = mapped_column(Text)
    approved_on: Mapped[date] = mapped_column(Date)
    disbursed_on: Mapped[date | None] = mapped_column(Date)
    closed_on: Mapped[date | None] = mapped_column(Date)
    created_at: Mapped[datetime] = mapped_column(DateTime)
    updated_at: Mapped[datetime] = mapped_column(DateTime)


class Instalment(AppendOnlyMixin, Base):
    """One scheduled instalment. Never edited: payments live in InstalmentPayment rows."""

    __tablename__ = "instalments"
    __table_args__ = (
        CheckConstraint("instalment_no >= 1", name="ck_instalments_no"),
        Index("uq_instalments_loan_no", "loan_id", "instalment_no", unique=True),
        Index("ix_instalments_loan_due", "loan_id", "due_date"),
    )

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    loan_id: Mapped[str] = mapped_column(Text, ForeignKey("loans.id"))
    instalment_no: Mapped[int] = mapped_column(Integer)
    due_date: Mapped[date] = mapped_column(Date)
    opening_balance: Mapped[Decimal] = mapped_column(MoneyColumn)
    emi: Mapped[Decimal] = mapped_column(MoneyColumn)
    principal: Mapped[Decimal] = mapped_column(MoneyColumn)
    interest: Mapped[Decimal] = mapped_column(MoneyColumn)
    closing_balance: Mapped[Decimal] = mapped_column(MoneyColumn)


class Repayment(Base):
    __tablename__ = "repayments"
    __table_args__ = (
        CheckConstraint("amount > 0", name="ck_repayments_amount"),
        Index("ix_repayments_loan", "loan_id", "posted_at"),
    )

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    loan_id: Mapped[str] = mapped_column(Text, ForeignKey("loans.id"))
    amount: Mapped[Decimal] = mapped_column(MoneyColumn)
    interest_allocated: Mapped[Decimal] = mapped_column(MoneyColumn)
    principal_allocated: Mapped[Decimal] = mapped_column(MoneyColumn)
    excess_to_principal: Mapped[Decimal] = mapped_column(
        MoneyColumn, default=Decimal("0.00"), server_default="0.00"
    )
    posted_by: Mapped[str] = mapped_column(Text, ForeignKey("users.id"))
    posted_by_role: Mapped[str] = mapped_column(Text)
    business_date: Mapped[date] = mapped_column(Date)
    posted_at: Mapped[datetime] = mapped_column(DateTime)


class InstalmentPayment(AppendOnlyMixin, Base):
    """Interest and principal paid against one instalment by one repayment."""

    __tablename__ = "instalment_payments"
    __table_args__ = (
        CheckConstraint("interest_paid >= 0", name="ck_instalment_payments_interest"),
        CheckConstraint("principal_paid >= 0", name="ck_instalment_payments_principal"),
        Index("ix_ipy_instalment", "instalment_id"),
        Index("ix_ipy_repayment", "repayment_id"),
    )

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    instalment_id: Mapped[str] = mapped_column(Text, ForeignKey("instalments.id"))
    repayment_id: Mapped[str] = mapped_column(Text, ForeignKey("repayments.id"))
    interest_paid: Mapped[Decimal] = mapped_column(MoneyColumn)
    principal_paid: Mapped[Decimal] = mapped_column(MoneyColumn)
    created_at: Mapped[datetime] = mapped_column(DateTime)


class Disbursement(Base):
    """The single full release of a loan (UNIQUE loan_id)."""

    __tablename__ = "disbursements"
    __table_args__ = (
        CheckConstraint(
            f"funding_source IN ({_FUNDING_SOURCES})", name="ck_disbursements_funding_source"
        ),
    )

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    loan_id: Mapped[str] = mapped_column(Text, ForeignKey("loans.id"), unique=True)
    released_amount: Mapped[Decimal] = mapped_column(MoneyColumn)
    funding_source: Mapped[str] = mapped_column(Text)
    reference: Mapped[str] = mapped_column(Text, unique=True)
    operator_id: Mapped[str] = mapped_column(Text, ForeignKey("users.id"))
    business_date: Mapped[date] = mapped_column(Date)
    disbursed_at: Mapped[datetime] = mapped_column(DateTime)
