"""Final approval: DOCS_VERIFIED application -> loan + schedule + APPROVE decision (E7-S3).

Every check runs before any write, and nothing is committed here: the caller's transaction
makes the loan, its append-only schedule, the decision, the state change and the audit entry
atomic (system-design 3.2). Rate and product name come from the application's pinned policy
version (BR-16); the schedule is anchored on the business date (BR-20).
"""

from datetime import date
from decimal import Decimal

from sqlalchemy.orm import Session

from src.domain.repayment_rules import build_schedule, emi
from src.domain.underwriting_rules import AUTO_APPROVE_OK
from src.repository.application_repository import ApplicationRepository
from src.repository.decision_repository import DecisionRepository
from src.repository.ids import IdSequenceRepository
from src.repository.loan_repository import LoanRepository
from src.repository.models.application import Application
from src.repository.models.decision import Decision
from src.repository.models.loan import Loan
from src.repository.schedule_repository import ScheduleRepository
from src.service.application_state_service import ApplicationStateService
from src.service.audit_service import AuditService
from src.service.authorization import require_role
from src.service.clock_service import ClockService
from src.service.policy_service import PolicyService
from src.types.enums import ApplicationState, AuditAction, DecisionOutcome, LoanState, Role
from src.types.errors import InvalidStateTransitionError, NotFoundError
from src.types.identity import Actor
from src.types.lending import ScheduleLine
from src.types.policy_document import PolicyDocument, Product

_LOAN_PREFIX = "LN"
_DECISION_PREFIX = "DEC"
_LOAN_ENTITY = "loan"
# The approval reason code: an engine-required code, so it exists in every pinned version.
APPROVAL_REASON_CODE = AUTO_APPROVE_OK
# No instalment is due on the approval date (instalment 1 falls a month later).
_NO_INTEREST_DUE = Decimal("0.00")


class LoanService:
    def __init__(self, session: Session) -> None:
        self._applications = ApplicationRepository(session)
        self._loans = LoanRepository(session)
        self._schedules = ScheduleRepository(session)
        self._decisions = DecisionRepository(session)
        self._ids = IdSequenceRepository(session)
        self._policies = PolicyService(session)
        self._states = ApplicationStateService(session)
        self._audit = AuditService(session)
        self._clock = ClockService(session)

    def approve(self, application_id: str, underwriter: Actor) -> Loan:
        """Approve a DOCS_VERIFIED application into an APPROVED loan with its schedule.

        Raises ForbiddenError (not an underwriter), NotFoundError (unknown application, or
        its product missing from the pinned version) or InvalidStateTransitionError (not
        DOCS_VERIFIED, so any non-VERIFIED document blocks approval); nothing is written then.
        """
        require_role(underwriter, Role.UNDERWRITER)
        application = self._docs_verified_application(application_id)
        product = self._pinned_product(application)
        approved_on = self._clock.today()
        schedule = build_schedule(
            application.amount, product.annual_rate, application.tenure_months, approved_on
        )
        loan = self._loans.add(self._new_loan(application, product, schedule, approved_on))
        self._schedules.add_schedule(loan.id, schedule)
        self._states.transition(application, ApplicationState.APPROVED, underwriter)
        self._record_approval(application, loan, underwriter)
        return loan

    def _docs_verified_application(self, application_id: str) -> Application:
        application = self._applications.get(application_id)
        if application is None:
            raise NotFoundError(f"Application {application_id} not found")
        if application.state != ApplicationState.DOCS_VERIFIED.value:
            raise InvalidStateTransitionError(
                f"Only DOCS_VERIFIED applications can be approved; {application.id} is "
                f"{application.state}"
            )
        return application

    def _pinned_product(self, application: Application) -> Product:
        detail = self._policies.get_version(application.policy_version)
        policy = PolicyDocument.model_validate(detail.model_dump()["document"])
        product = next((p for p in policy.products if p.code == application.product_code), None)
        if product is None:
            raise NotFoundError(
                f"Product {application.product_code} not found in policy version "
                f"{application.policy_version}"
            )
        return product

    def _new_loan(
        self,
        application: Application,
        product: Product,
        schedule: list[ScheduleLine],
        approved_on: date,
    ) -> Loan:
        total_interest = sum((line.interest for line in schedule), Decimal("0.00"))
        now = self._clock.now_utc()
        return Loan(
            id=self._ids.next_id(_LOAN_PREFIX),
            application_id=application.id,
            applicant_id=application.applicant_id,
            product_code=product.code,
            product_name=product.name,
            policy_version=application.policy_version,
            approved_amount=application.amount,
            annual_rate=product.annual_rate,
            tenure_months=application.tenure_months,
            emi=emi(application.amount, product.annual_rate, application.tenure_months),
            total_interest=total_interest,
            total_payable=application.amount + total_interest,
            outstanding_principal=application.amount,
            outstanding_interest=_NO_INTEREST_DUE,
            state=LoanState.APPROVED.value,
            approved_on=approved_on,
            created_at=now,
            updated_at=now,
        )

    def _record_approval(self, application: Application, loan: Loan, underwriter: Actor) -> None:
        self._decisions.add(
            Decision(
                id=self._ids.next_id(_DECISION_PREFIX),
                application_id=application.id,
                outcome=DecisionOutcome.APPROVE.value,
                reason_codes=[APPROVAL_REASON_CODE],
                policy_version=application.policy_version,
                decided_by=underwriter.user_id,
                decided_by_role=underwriter.role.value,
                comment=None,
                decided_at=self._clock.now_utc(),
                business_date=self._clock.today(),
            )
        )
        self._audit.record(
            underwriter.user_id,
            underwriter.role,
            AuditAction.LOAN_APPROVED,
            _LOAN_ENTITY,
            loan.id,
            f"Loan {loan.id} approved for {application.id}: {loan.approved_amount} at "
            f"{loan.annual_rate}% over {loan.tenure_months} months",
            application.policy_version,
            changes={
                "application_id": application.id,
                "approved_amount": str(loan.approved_amount),
                "annual_rate": str(loan.annual_rate),
                "tenure_months": loan.tenure_months,
                "emi": str(loan.emi),
            },
        )
