"""Repayment posting: interest-first allocation, bucket recalculation and closure (E8-S3)."""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import cast

from sqlalchemy.orm import Session

from src.repository.application_repository import ApplicationRepository
from src.repository.ids import IdSequenceRepository
from src.repository.loan_repository import LoanRepository
from src.repository.models.application import Application
from src.repository.models.loan import InstalmentPayment, Loan, Repayment
from src.repository.repayment_repository import RepaymentRepository
from src.repository.schedule_repository import ScheduleRepository
from src.service import loan_figures
from src.service.application_state_service import ApplicationStateService
from src.service.audit_service import AuditService
from src.service.authorization import require_any_role
from src.service.clock_service import ClockService
from src.service.delinquency_service import DelinquencyService
from src.service.loan_query_service import LoanQueryService
from src.types.enums import ApplicationState, AuditAction, LoanState, Role
from src.types.errors import InvalidStateTransitionError, NotFoundError, ValidationError
from src.types.identity import Actor
from src.types.lending import Allocation, InstalmentAllocation
from src.types.money import Money

_REPAYMENT_PREFIX = "RPY"
_PAYMENT_PREFIX = "IPY"
_LOAN_ENTITY = "loan"
_ZERO = Decimal("0.00")
_CENT = Decimal("0.01")


@dataclass
class _Slot:
    """Working copy of one unpaid instalment: what is still owed and what this posting pays."""

    instalment_id: str
    due_date: date
    interest_left: Decimal
    principal_left: Decimal
    interest_paid: Decimal = _ZERO
    principal_paid: Decimal = _ZERO


class _Pot:
    """The money of one posting, handed out in the BR-12 order."""

    def __init__(self, amount: Decimal) -> None:
        self.left = amount

    def pay_interest(self, slot: _Slot) -> None:
        take = min(self.left, slot.interest_left)
        slot.interest_left -= take
        slot.interest_paid += take
        self.left -= take

    def pay_principal(self, slot: _Slot) -> Decimal:
        take = min(self.left, slot.principal_left)
        slot.principal_left -= take
        slot.principal_paid += take
        self.left -= take
        return take


def _validate_amount(amount: Decimal) -> None:
    """Positive, finite, at most 2 decimal places; nothing is rounded silently."""
    if isinstance(amount, bool) or not isinstance(amount, Decimal) or not amount.is_finite():
        raise ValidationError("Amount must be a decimal number")
    if amount <= _ZERO:
        raise ValidationError("Amount must be greater than zero")
    if amount != amount.quantize(_CENT):
        raise ValidationError("Amount must have at most 2 decimal places")


def _allocate(slots: list[_Slot], amount: Decimal, business_date: date) -> Allocation:
    """Spread `amount` over unpaid instalments (data-models 6), mutating `slots`.

    1. interest of due instalments, 2. their principal (both oldest first), 3. the next
    not-yet-due instalment (interest, then principal), 4. the rest as principal of later
    instalments (excess_to_principal). Raises ValidationError when more than the loan's
    remaining principal and interest is offered.
    """
    due = [slot for slot in slots if slot.due_date <= business_date]
    upcoming = [slot for slot in slots if slot.due_date > business_date]
    pot = _Pot(amount)
    for slot in due:
        pot.pay_interest(slot)
    for slot in due:
        pot.pay_principal(slot)
    excess = _ZERO
    if upcoming:
        pot.pay_interest(upcoming[0])
        pot.pay_principal(upcoming[0])
        for slot in upcoming[1:]:
            excess += pot.pay_principal(slot)
    if pot.left > _ZERO:
        raise ValidationError("Amount exceeds what is owed on the loan")
    lines = tuple(
        InstalmentAllocation(
            instalment_id=slot.instalment_id,
            interest=Money(slot.interest_paid),
            principal=Money(slot.principal_paid),
        )
        for slot in slots
        if slot.interest_paid or slot.principal_paid
    )
    interest = sum((slot.interest_paid for slot in slots), _ZERO)
    principal = sum((slot.principal_paid for slot in slots), _ZERO)
    return Allocation(
        interest_allocated=Money(interest),
        principal_allocated=Money(principal),
        excess_to_principal=Money(excess),
        lines=lines,
    )


class RepaymentService:
    def __init__(self, session: Session) -> None:
        self._loans = LoanRepository(session)
        self._applications = ApplicationRepository(session)
        self._schedules = ScheduleRepository(session)
        self._repayments = RepaymentRepository(session)
        self._ids = IdSequenceRepository(session)
        self._states = ApplicationStateService(session)
        self._audit = AuditService(session)
        self._clock = ClockService(session)
        self._delinquency = DelinquencyService(session)
        self._queries = LoanQueryService(session)

    def post(self, loan_id: str, amount: Decimal, actor: Actor) -> Repayment:
        """Post a repayment to an ACTIVE loan, recalculate its bucket and close it when repaid.

        Raises ValidationError (amount not positive, over 2 dp, or above what is owed),
        NotFoundError (unknown loan) or InvalidStateTransitionError (loan not ACTIVE); nothing
        is written in any of those cases.
        """
        require_any_role(actor, Role.OPERATIONS, Role.APPLICANT)
        _validate_amount(amount)
        loan = self._active_loan(loan_id, actor)
        today = self._clock.today()
        allocation = _allocate(self._slots(loan.id), amount, today)
        repayment = self._store(loan, amount, allocation, actor, today)
        loan.outstanding_principal -= allocation.principal_allocated
        loan.updated_at = self._clock.now_utc()
        self._recalculate(loan, today)
        self._audit.record(
            actor.user_id,
            actor.role,
            AuditAction.REPAYMENT_POSTED,
            _LOAN_ENTITY,
            loan.id,
            f"Repayment {repayment.id} of {amount}: interest {allocation.interest_allocated}, "
            f"principal {allocation.principal_allocated}",
            loan.policy_version,
        )
        if loan.outstanding_principal == _ZERO and loan.outstanding_interest == _ZERO:
            self._close(loan, actor, today)
        return repayment

    def _active_loan(self, loan_id: str, actor: Actor) -> Loan:
        loan = self._loans.get(loan_id)
        if loan is None or (actor.role is Role.APPLICANT and loan.applicant_id != actor.user_id):
            raise NotFoundError("Loan not found")
        if loan.state != LoanState.ACTIVE.value:
            raise InvalidStateTransitionError(
                f"Loan is {loan.state}; only ACTIVE loans accept repayments"
            )
        return loan

    def _slots(self, loan_id: str) -> list[_Slot]:
        paid = self._schedules.paid_totals(loan_id)
        slots: list[_Slot] = []
        for instalment in self._schedules.unpaid_instalments(loan_id):
            interest_paid, principal_paid = paid.get(instalment.id, (_ZERO, _ZERO))
            slots.append(
                _Slot(
                    instalment_id=instalment.id,
                    due_date=instalment.due_date,
                    interest_left=max(instalment.interest - interest_paid, _ZERO),
                    principal_left=max(instalment.principal - principal_paid, _ZERO),
                )
            )
        return slots

    def _store(
        self, loan: Loan, amount: Decimal, allocation: Allocation, actor: Actor, today: date
    ) -> Repayment:
        now = self._clock.now_utc()
        repayment = self._repayments.add(
            Repayment(
                id=self._ids.next_id(_REPAYMENT_PREFIX),
                loan_id=loan.id,
                amount=amount,
                interest_allocated=allocation.interest_allocated,
                principal_allocated=allocation.principal_allocated,
                excess_to_principal=allocation.excess_to_principal,
                posted_by=actor.user_id,
                posted_by_role=actor.role.value,
                business_date=today,
                posted_at=now,
            )
        )
        for line in allocation.lines:
            self._schedules.add_payment(
                InstalmentPayment(
                    id=self._ids.next_id(_PAYMENT_PREFIX),
                    instalment_id=line.instalment_id,
                    repayment_id=repayment.id,
                    interest_paid=line.interest,
                    principal_paid=line.principal,
                    created_at=now,
                )
            )
        return repayment

    def _recalculate(self, loan: Loan, today: date) -> None:
        """BR-12/BR-13: refresh outstanding interest, dpd and bucket from the schedule."""
        progress = self._queries.progress(loan.id)
        loan.outstanding_interest = loan_figures.outstanding_interest(progress, today)
        loan.dpd = self._delinquency.dpd(loan, today)
        loan.bucket = self._delinquency.bucket_for(loan.dpd).value

    def _close(self, loan: Loan, actor: Actor, today: date) -> None:
        application = cast(Application, self._applications.get(loan.application_id))
        self._states.transition(application, ApplicationState.CLOSED, actor)
        loan.state = LoanState.CLOSED.value
        loan.closed_on = today
        self._audit.record(
            actor.user_id,
            actor.role,
            AuditAction.LOAN_CLOSED,
            _LOAN_ENTITY,
            loan.id,
            "Loan fully repaid and closed",
            loan.policy_version,
        )
