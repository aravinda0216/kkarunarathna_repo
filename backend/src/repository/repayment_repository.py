"""Repayments: insert-only history per loan."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from src.repository.models.loan import Repayment


class RepaymentRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def add(self, repayment: Repayment) -> Repayment:
        self._session.add(repayment)
        self._session.flush()
        return repayment

    def list_for_loan(self, loan_id: str) -> list[Repayment]:
        """A loan's repayments, newest first."""
        return list(
            self._session.scalars(
                select(Repayment)
                .where(Repayment.loan_id == loan_id)
                .order_by(Repayment.posted_at.desc(), Repayment.id.desc())
            )
        )
