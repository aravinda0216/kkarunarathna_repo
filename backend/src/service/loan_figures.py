"""Pure schedule-progress math shared by loan queries, repayment and delinquency (data-models 6)."""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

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
