"""Append-only repayment schedules and the payments made against them (E7-S2 AC2, AC3)."""

from collections import defaultdict
from collections.abc import Sequence
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from src.repository.ids import IdSequenceRepository
from src.repository.models.loan import Instalment, InstalmentPayment
from src.types.lending import ScheduleLine

_INSTALMENT_PREFIX = "INS"
_ZERO = Decimal("0.00")


class ScheduleRepository:
    """No instalment is ever edited: progress is recorded as InstalmentPayment rows."""

    def __init__(self, session: Session) -> None:
        self._session = session
        self._ids = IdSequenceRepository(session)

    def add_schedule(self, loan_id: str, lines: Sequence[ScheduleLine]) -> list[Instalment]:
        """Persist a loan's whole schedule; a second schedule for the loan raises IntegrityError."""
        instalments = [
            Instalment(
                id=self._ids.next_id(_INSTALMENT_PREFIX),
                loan_id=loan_id,
                **line.model_dump(),
            )
            for line in lines
        ]
        self._session.add_all(instalments)
        self._session.flush()
        return instalments

    def list_instalments(self, loan_id: str) -> list[Instalment]:
        """The loan's instalments in instalment-number order."""
        return list(
            self._session.scalars(
                select(Instalment)
                .where(Instalment.loan_id == loan_id)
                .order_by(Instalment.instalment_no)
            )
        )

    def add_payment(self, payment: InstalmentPayment) -> InstalmentPayment:
        self._session.add(payment)
        self._session.flush()
        return payment

    def unpaid_instalments(self, loan_id: str) -> list[Instalment]:
        """Instalments not yet settled, by due date.

        Settled means paid interest >= interest AND paid principal >= principal, summed over
        all payments (data-models 3.16); an overpaid component does not cover the other.
        Sums are taken in Python on Decimal values so no float rounding is involved.
        """
        instalments = self.list_instalments(loan_id)
        paid: dict[str, list[Decimal]] = defaultdict(lambda: [_ZERO, _ZERO])
        payments = self._session.scalars(
            select(InstalmentPayment).where(
                InstalmentPayment.instalment_id.in_([i.id for i in instalments])
            )
        )
        for payment in payments:
            totals = paid[payment.instalment_id]
            totals[0] += payment.interest_paid
            totals[1] += payment.principal_paid
        unpaid = [
            instalment
            for instalment in instalments
            if paid[instalment.id][0] < instalment.interest
            or paid[instalment.id][1] < instalment.principal
        ]
        return sorted(unpaid, key=lambda i: (i.due_date, i.instalment_no))

    def paid_totals(self, loan_id: str) -> dict[str, tuple[Decimal, Decimal]]:
        """Summed (interest_paid, principal_paid) per instalment id; unpaid ones are absent."""
        totals: dict[str, tuple[Decimal, Decimal]] = {}
        payments = self._session.scalars(
            select(InstalmentPayment)
            .join(Instalment, Instalment.id == InstalmentPayment.instalment_id)
            .where(Instalment.loan_id == loan_id)
        )
        for payment in payments:
            interest, principal = totals.get(payment.instalment_id, (_ZERO, _ZERO))
            totals[payment.instalment_id] = (
                interest + payment.interest_paid,
                principal + payment.principal_paid,
            )
        return totals
