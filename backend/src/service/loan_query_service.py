"""Read access to loans, their repayment progress and their list rows (LoanSummary)."""

from collections.abc import Sequence
from datetime import date
from decimal import Decimal
from typing import cast

from sqlalchemy.orm import Session

from src.repository.application_repository import ApplicationRepository
from src.repository.loan_repository import LoanRepository
from src.repository.models.application import Application
from src.repository.models.loan import Loan
from src.repository.schedule_repository import ScheduleRepository
from src.repository.user_repository import UserRepository
from src.service import loan_figures
from src.service.clock_service import ClockService
from src.service.loan_figures import InstalmentProgress
from src.types.enums import ApplicationState, Bucket, LoanState, Role
from src.types.errors import NotFoundError
from src.types.identity import Actor
from src.types.pagination import Page
from src.types.views.loan_views import LoanSummary

_NOTHING_PAID = (Decimal("0.00"), Decimal("0.00"))
_LOAN_NOT_FOUND = "Loan not found"


class LoanQueryService:
    def __init__(self, session: Session) -> None:
        self._loans = LoanRepository(session)
        self._schedules = ScheduleRepository(session)
        self._users = UserRepository(session)
        self._applications = ApplicationRepository(session)
        self._clock = ClockService(session)

    def active_loans(self) -> list[Loan]:
        """ACTIVE loans, oldest first. CLOSED and undisbursed APPROVED loans are not included."""
        return self._loans.list(states=[LoanState.ACTIVE])

    def get_loan(self, loan_id: str) -> Loan:
        loan = self._loans.get(loan_id)
        if loan is None:
            raise NotFoundError(_LOAN_NOT_FOUND)
        return loan

    def get_visible_loan(self, loan_id: str, actor: Actor) -> Loan:
        """The loan, unless an APPLICANT asks for someone else's (then 'not found', no leak)."""
        loan = self.get_loan(loan_id)
        if actor.role is Role.APPLICANT and loan.applicant_id != actor.user_id:
            raise NotFoundError(_LOAN_NOT_FOUND)
        return loan

    def application_state(self, loan: Loan) -> ApplicationState:
        """State of the loan's application (loans.application_id is a foreign key)."""
        application = cast(Application, self._applications.get(loan.application_id))
        return ApplicationState(application.state)

    def summarise(self, loan: Loan) -> LoanSummary:
        return self._summaries([loan])[0]

    def pending_disbursements(self, limit: int, offset: int) -> Page[LoanSummary]:
        """APPROVED loans awaiting disbursement, oldest approved_on first (EP-30)."""
        approved = sorted(
            self._loans.list(states=[LoanState.APPROVED]), key=lambda loan: loan.approved_on
        )
        window = approved[offset : offset + limit]
        return Page(items=self._summaries(window), total=len(approved), limit=limit, offset=offset)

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

    def _summaries(self, loans: Sequence[Loan]) -> list[LoanSummary]:
        # loans.applicant_id is a foreign key to users, so every applicant has a name.
        names = self._users.display_names({loan.applicant_id for loan in loans})
        today = self._clock.today()
        return [self._summary(loan, names[loan.applicant_id], today) for loan in loans]

    def _summary(self, loan: Loan, applicant_name: str, today: date) -> LoanSummary:
        # A CLOSED loan owes nothing: interest of instalments it prepaid is never charged.
        progress = [] if loan.state == LoanState.CLOSED.value else self.progress(loan.id)
        return LoanSummary(
            id=loan.id,
            application_id=loan.application_id,
            applicant_id=loan.applicant_id,
            applicant_name=applicant_name,
            product_code=loan.product_code,
            product_name=loan.product_name,
            approved_amount=loan.approved_amount,
            annual_rate=loan.annual_rate,
            tenure_months=loan.tenure_months,
            emi=loan.emi,
            outstanding_principal=loan.outstanding_principal,
            outstanding_interest=loan.outstanding_interest,
            dpd=loan.dpd,
            bucket=Bucket(loan.bucket),
            state=LoanState(loan.state),
            approved_on=loan.approved_on,
            disbursed_on=loan.disbursed_on,
            next_due_date=loan_figures.next_due_date(progress),
            total_overdue=loan_figures.total_overdue(progress, today),
        )
