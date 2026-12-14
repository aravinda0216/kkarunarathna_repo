"""Disbursements: insert-only, at most one per loan (E7-S2 AC4)."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from src.repository.models.loan import Disbursement


class DisbursementRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def add(self, disbursement: Disbursement) -> Disbursement:
        """A second disbursement for the same loan raises IntegrityError."""
        self._session.add(disbursement)
        self._session.flush()
        return disbursement

    def get_for_loan(self, loan_id: str) -> Disbursement | None:
        return self._session.scalars(
            select(Disbursement).where(Disbursement.loan_id == loan_id)
        ).one_or_none()
