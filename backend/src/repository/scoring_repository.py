"""Bureau reports and credit scores: insert-only, one of each per application."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from src.repository.models.application import BureauReport, CreditScore


class ScoringRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def add_bureau_report(self, report: BureauReport) -> BureauReport:
        self._session.add(report)
        self._session.flush()
        return report

    def get_bureau_report(self, application_id: str) -> BureauReport | None:
        return self._session.scalars(
            select(BureauReport).where(BureauReport.application_id == application_id)
        ).one_or_none()

    def add_credit_score(self, score: CreditScore) -> CreditScore:
        self._session.add(score)
        self._session.flush()
        return score

    def get_credit_score(self, application_id: str) -> CreditScore | None:
        return self._session.scalars(
            select(CreditScore).where(CreditScore.application_id == application_id)
        ).one_or_none()
