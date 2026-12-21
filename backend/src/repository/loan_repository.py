"""Loans: mutable balances, bucket and state (E7-S2 AC1, AC4)."""

import builtins
from collections.abc import Collection

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from src.repository.models.identity import User
from src.repository.models.loan import Loan


class LoanRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def add(self, loan: Loan) -> Loan:
        self._session.add(loan)
        self._session.flush()
        return loan

    def get(self, loan_id: str) -> Loan | None:
        return self._session.get(Loan, loan_id)

    def get_by_application_id(self, application_id: str) -> Loan | None:
        """The loan of an application (at most one: application_id is unique), or None."""
        return self._session.scalars(
            select(Loan).where(Loan.application_id == application_id)
        ).one_or_none()

    def list(
        self,
        states: Collection[str] | None = None,
        buckets: Collection[str] | None = None,
        product_code: str | None = None,
    ) -> builtins.list[Loan]:
        """Loans matching every filter given, oldest first."""
        statement = select(Loan)
        if states is not None:
            statement = statement.where(Loan.state.in_([str(state) for state in states]))
        if buckets is not None:
            statement = statement.where(Loan.bucket.in_([str(bucket) for bucket in buckets]))
        if product_code is not None:
            statement = statement.where(Loan.product_code == product_code)
        return builtins.list(self._session.scalars(statement.order_by(Loan.created_at, Loan.id)))

    def search(
        self,
        limit: int,
        offset: int,
        applicant_id: str | None = None,
        states: Collection[str] | None = None,
        buckets: Collection[str] | None = None,
        product_code: str | None = None,
        needle: str | None = None,
    ) -> tuple[builtins.list[Loan], int]:
        """One page of loans, newest approval first, and the total matching every filter.

        `applicant_id` scopes the query at the data layer. `needle` is a case-insensitive
        substring of the loan id, application id or applicant name; LIKE wildcards in it are
        escaped and it is always a bound parameter.
        """
        statement = select(Loan)
        if applicant_id is not None:
            statement = statement.where(Loan.applicant_id == applicant_id)
        if states is not None:
            statement = statement.where(Loan.state.in_([str(state) for state in states]))
        if buckets is not None:
            statement = statement.where(Loan.bucket.in_([str(bucket) for bucket in buckets]))
        if product_code is not None:
            statement = statement.where(Loan.product_code == product_code)
        if needle:
            names = select(User.id).where(User.display_name.icontains(needle, autoescape=True))
            statement = statement.where(
                or_(
                    Loan.id.icontains(needle, autoescape=True),
                    Loan.application_id.icontains(needle, autoescape=True),
                    Loan.applicant_id.in_(names),
                )
            )
        total = self._session.scalar(select(func.count()).select_from(statement.subquery()))
        page = statement.order_by(Loan.approved_on.desc(), Loan.id.desc())
        rows = self._session.scalars(page.limit(limit).offset(offset))
        return builtins.list(rows), int(total or 0)
