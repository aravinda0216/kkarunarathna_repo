"""One step per call for the demo seed: every action goes through the real service (D12)."""

from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy.orm import Session

from src.repository.loan_repository import LoanRepository
from src.repository.models.loan import Loan
from src.repository.user_repository import UserRepository
from src.service.application_service import ApplicationService
from src.service.business_date_service import BusinessDateService
from src.service.clock_service import ClockService
from src.service.delinquency_service import DelinquencyService
from src.service.disbursement_service import DisbursementService
from src.service.document_service import DocumentService, list_documents
from src.service.emi_calculator import add_months
from src.service.loan_service import LoanService
from src.service.repayment_service import RepaymentService
from src.service.seed.scenario_models import ApplicationScenario
from src.service.underwriting_service import UnderwritingService
from src.types.enums import FundingSource, Role
from src.types.identity import Actor
from src.types.views.application_views import ApplicationDetail, SubmitApplicationCommand

# Applicants are born `age_years` and this many days before the submission date, so the age
# on that date is exactly `age_years` whatever the month lengths.
_BIRTHDAY_SLACK_DAYS = 40
_DOCUMENT_BYTES = b"%PDF-1.4 synthetic seed document"


class SeedError(RuntimeError):
    """The scenario file disagrees with what the real services produced."""


class SeedActions:
    def __init__(self, session: Session, funding_source: FundingSource) -> None:
        self._session = session
        self._funding_source = funding_source
        self._clock = ClockService(session)
        self._users = UserRepository(session)
        self._operations = self.actor("u-operations", Role.OPERATIONS)
        self._underwriter = self.actor("u-underwriter", Role.UNDERWRITER)

    def actor(self, user_id: str, role: Role) -> Actor:
        user = self._users.get(user_id)
        if user is None or user.role != role.value:
            raise SeedError(f"Seed user {user_id} with role {role.value} is missing")
        return Actor(user_id=user.id, role=role, display_name=user.display_name)

    def advance_to(self, target: date) -> None:
        days = (target - self._clock.today()).days
        if days > 0:
            BusinessDateService(self._session).advance(days, self._operations)

    def submit(self, scenario: ApplicationScenario) -> ApplicationDetail:
        applicant = self.actor(scenario.applicant_id, Role.APPLICANT)
        born = add_months(self._clock.today(), -12 * scenario.age_years)
        command = SubmitApplicationCommand(
            product_code=scenario.product_code,
            amount=scenario.amount,
            tenure_months=scenario.tenure_months,
            declared_monthly_income=scenario.declared_monthly_income,
            date_of_birth=born - timedelta(days=_BIRTHDAY_SLACK_DAYS),
            pan=scenario.pan,
            aadhaar=scenario.aadhaar,
        )
        detail = ApplicationService(self._session).submit(applicant, command)
        if detail.decision.outcome != scenario.expected_outcome:
            raise SeedError(
                f"{scenario.key}: decided {detail.decision.outcome}, "
                f"scenario expects {scenario.expected_outcome}"
            )
        return detail

    def disburse_loan(self, scenario: ApplicationScenario, application_id: str) -> str:
        """Upload and verify the whole checklist, approve, then disburse; returns the loan id."""
        applicant = self.actor(scenario.applicant_id, Role.APPLICANT)
        documents = DocumentService(self._session)
        review = UnderwritingService(self._session)
        for item in list_documents(self._session, application_id):
            documents.upload(
                application_id,
                item.id,
                f"{item.document_type.lower()}.pdf",
                len(_DOCUMENT_BYTES),
                _DOCUMENT_BYTES,
                content_type="application/pdf",
                actor=applicant,
            )
            review.verify(item.id, self._underwriter)
        loan = LoanService(self._session).approve(application_id, self._underwriter)
        DisbursementService(self._session).disburse(loan.id, self._funding_source, self._operations)
        return loan.id

    def repay(self, loan_id: str, emis: int) -> None:
        loan = self.loan(loan_id)
        RepaymentService(self._session).post(loan_id, Decimal(loan.emi) * emis, self._operations)

    def run_eod(self) -> None:
        DelinquencyService(self._session).run_eod(self._operations)

    def loan(self, loan_id: str) -> Loan:
        loan = LoanRepository(self._session).get(loan_id)
        if loan is None:
            raise SeedError(f"Loan {loan_id} was not created")
        return loan
