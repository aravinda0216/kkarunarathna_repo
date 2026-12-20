"""Single full-release disbursement of an approved loan (E8-S2, AC-08, BR-20)."""

from decimal import Decimal
from typing import cast

from sqlalchemy.orm import Session

from src.repository.adapters.disbursement_rail_stub import DisbursementRailStub
from src.repository.application_repository import ApplicationRepository
from src.repository.disbursement_repository import DisbursementRepository
from src.repository.ids import IdSequenceRepository
from src.repository.loan_repository import LoanRepository
from src.repository.models.application import Application
from src.repository.models.loan import Disbursement, Loan
from src.service.application_state_service import ApplicationStateService
from src.service.audit_service import AuditService
from src.service.authorization import require_role
from src.service.clock_service import ClockService
from src.types.enums import ApplicationState, AuditAction, FundingSource, LoanState, Role
from src.types.errors import InvalidStateTransitionError, NotFoundError, ValidationError
from src.types.identity import Actor
from src.types.money import Money
from src.types.ports import DisbursementRailPort

_DISBURSEMENT_PREFIX = "DSB"
_LOAN_ENTITY = "loan"


class DisbursementService:
    def __init__(self, session: Session, rail: DisbursementRailPort | None = None) -> None:
        self._loans = LoanRepository(session)
        self._applications = ApplicationRepository(session)
        self._disbursements = DisbursementRepository(session)
        self._ids = IdSequenceRepository(session)
        self._states = ApplicationStateService(session)
        self._audit = AuditService(session)
        self._clock = ClockService(session)
        self._rail = rail or DisbursementRailStub()

    def disburse(
        self,
        loan_id: str,
        funding_source: FundingSource | str,
        operator: Actor,
        amount: Decimal | None = None,
    ) -> Disbursement:
        """Release the whole approved amount of an APPROVED loan and activate it.

        Raises NotFoundError (unknown loan), InvalidStateTransitionError (not APPROVED) or
        ValidationError (unknown funding source, or an explicit amount that is not exactly
        the approved amount); nothing is written in any of those cases. The repayment
        schedule is never touched (BR-20: it stays anchored on the approval date).
        """
        require_role(operator, Role.OPERATIONS)
        loan = self._loans.get(loan_id)
        if loan is None:
            raise NotFoundError("Loan not found")
        if loan.state != LoanState.APPROVED.value:
            raise InvalidStateTransitionError(f"Loan is {loan.state}; only APPROVED loans disburse")
        source = _funding_source(funding_source)
        _check_amount(amount, loan)

        acknowledgement = self._rail.send(loan.id, Money(loan.approved_amount), source.value)
        return self._record_release(loan, source, operator, acknowledgement)

    def _record_release(
        self, loan: Loan, source: FundingSource, operator: Actor, acknowledgement: object
    ) -> Disbursement:
        """Activate the loan and persist the disbursement and its audit entry."""
        disbursement_id = self._ids.next_id(_DISBURSEMENT_PREFIX)
        sequence = disbursement_id.removeprefix(f"{_DISBURSEMENT_PREFIX}-")
        # loans.application_id is a foreign key, so the application always exists.
        application = cast(Application, self._applications.get(loan.application_id))
        self._states.transition(application, ApplicationState.DISBURSED, operator)
        self._states.transition(application, ApplicationState.ACTIVE, operator)
        today = self._clock.today()
        now = self._clock.now_utc()
        loan.state = LoanState.ACTIVE.value
        loan.disbursed_on = today
        loan.updated_at = now
        disbursement = self._disbursements.add(
            Disbursement(
                id=disbursement_id,
                loan_id=loan.id,
                released_amount=loan.approved_amount,
                funding_source=source.value,
                reference=f"{source.value}-{sequence}",
                operator_id=operator.user_id,
                business_date=today,
                disbursed_at=now,
            )
        )
        self._audit.record(
            operator.user_id,
            operator.role,
            AuditAction.LOAN_DISBURSED,
            _LOAN_ENTITY,
            loan.id,
            f"Disbursed {loan.approved_amount} via {source.value} "
            f"(reference {disbursement.reference}, rail {acknowledgement})",
            loan.policy_version,
        )
        return disbursement


def _funding_source(value: FundingSource | str) -> FundingSource:
    try:
        return FundingSource(value)
    except ValueError as error:
        allowed = ", ".join(source.value for source in FundingSource)
        raise ValidationError(f"Funding source must be one of {allowed}") from error


def _check_amount(amount: Decimal | None, loan: Loan) -> None:
    """An explicit amount must be a Decimal equal to the approved amount (single full release)."""
    if amount is None:
        return
    if not isinstance(amount, Decimal) or amount != loan.approved_amount:
        raise ValidationError("Amount must equal the approved amount (single full release)")
