"""Read access to loans and their repayment progress for the delinquency and portfolio services."""

from decimal import Decimal

from sqlalchemy.orm import Session

from src.repository.loan_repository import LoanRepository
from src.repository.models.loan import Loan
from src.repository.schedule_repository import ScheduleRepository
from src.service.loan_figures import InstalmentProgress
from src.types.enums import LoanState

_NOTHING_PAID = (Decimal("0.00"), Decimal("0.00"))


class LoanQueryService:
    def __init__(self, session: Session) -> None:
        self._loans = LoanRepository(session)
        self._schedules = ScheduleRepository(session)

    def active_loans(self) -> list[Loan]:
        """ACTIVE loans, oldest first. CLOSED and undisbursed APPROVED loans are not included."""
        return self._loans.list(states=[LoanState.ACTIVE])

    def progress(self, loan_id: str) -> list[InstalmentProgress]:
        """The loan's instalments with what has been paid against each, in instalment order."""
        paid = self._schedules.paid_totals(loan_id)
        progress: list[InstalmentProgress] = []
        for instalment in self._schedules.list_instalments(loan_id):
            interest_paid, principal_paid = paid.get(instalment.id, _NOTHING_PAID)
            progress.append(
                InstalmentProgress(
                    due_date=instalment.due_date,
                    interest=instalment.interest,
                    principal=instalment.principal,
                    interest_paid=interest_paid,
                    principal_paid=principal_paid,
                )
            )
        return progress
