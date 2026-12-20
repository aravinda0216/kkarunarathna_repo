"""Pure schedule-progress math shared by loan queries, repayment and delinquency (data-models 6)."""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from src.types.enums import PaymentStatus

_ZERO = Decimal("0.00")


@dataclass(frozen=True)
class InstalmentProgress:
    """An instalment with the amounts already paid against it."""

    due_date: date
    interest: Decimal
    principal: Decimal
    interest_paid: Decimal
    principal_paid: Decimal


def is_settled(instalment: InstalmentProgress) -> bool:
    """Settled when both interest and principal are fully paid."""
    return (
        instalment.interest_paid >= instalment.interest
        and instalment.principal_paid >= instalment.principal
    )


def outstanding_interest(instalments: Iterable[InstalmentProgress], as_of: date) -> Decimal:
    """Unpaid interest over instalments with due_date <= as_of."""
    return sum(
        (max(i.interest - i.interest_paid, _ZERO) for i in instalments if i.due_date <= as_of),
        _ZERO,
    )


def total_overdue(instalments: Iterable[InstalmentProgress], as_of: date) -> Decimal:
    """Unpaid principal plus interest over instalments with due_date < as_of."""
    return sum(
        (
            max(i.principal - i.principal_paid, _ZERO) + max(i.interest - i.interest_paid, _ZERO)
            for i in instalments
            if i.due_date < as_of
        ),
        _ZERO,
    )


def next_due_date(instalments: Iterable[InstalmentProgress]) -> date | None:
    """Due date of the oldest unpaid instalment, or None when everything is settled."""
    return min((i.due_date for i in instalments if not is_settled(i)), default=None)


def oldest_overdue_due_date(instalments: Iterable[InstalmentProgress], as_of: date) -> date | None:
    """Due date of the oldest unpaid instalment with due_date < as_of."""
    return min(
        (i.due_date for i in instalments if i.due_date < as_of and not is_settled(i)),
        default=None,
    )


def payment_status(instalment: InstalmentProgress) -> PaymentStatus:
    """PAID when settled, else PARTIALLY_PAID once anything was paid, else UNPAID (AMD-003)."""
    if is_settled(instalment):
        return PaymentStatus.PAID
    if instalment.interest_paid > _ZERO or instalment.principal_paid > _ZERO:
        return PaymentStatus.PARTIALLY_PAID
    return PaymentStatus.UNPAID


def is_overdue(instalment: InstalmentProgress, as_of: date) -> bool:
    """Unsettled and due strictly before the business date (an instalment due today is not)."""
    return not is_settled(instalment) and instalment.due_date < as_of


def payoff_amount(
    outstanding_principal: Decimal,
    outstanding_interest: Decimal,
    instalments: Iterable[InstalmentProgress],
    as_of: date,
) -> Decimal:
    """Balances plus the unpaid interest of the next not-yet-due instalment (data-models 6)."""
    upcoming = min(
        (i for i in instalments if i.due_date > as_of and not is_settled(i)),
        key=lambda i: i.due_date,
        default=None,
    )
    next_interest = _ZERO if upcoming is None else upcoming.interest - upcoming.interest_paid
    return outstanding_principal + outstanding_interest + next_interest
