"""Delinquency rules: overdue amounts, days past due and buckets (BR-13, E8-S1, AMD-002).

Dates are the simulated business date (BR-20), never the wall clock.
"""

from collections.abc import Iterable
from datetime import date
from decimal import Decimal

from src.domain.repayment_rules import InstalmentProgress, is_settled
from src.types.enums import Bucket

_ZERO = Decimal("0.00")


def oldest_overdue_due_date(instalments: Iterable[InstalmentProgress], as_of: date) -> date | None:
    """Due date of the oldest unpaid instalment with due_date < as_of."""
    return min(
        (i.due_date for i in instalments if i.due_date < as_of and not is_settled(i)),
        default=None,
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


def days_past_due(instalments: Iterable[InstalmentProgress], business_date: date) -> int:
    """Days from the oldest unpaid instalment due before `business_date` (0 if none).

    "Unpaid" is the component-wise rule of AMD-002 (`is_settled`).
    """
    oldest = oldest_overdue_due_date(instalments, business_date)
    return 0 if oldest is None else (business_date - oldest).days


def bucket_for(dpd: int) -> Bucket:
    """BR-13: 0 CURRENT, 1-30 DPD_30, 31-60 DPD_60, 61-90 DPD_90, above 90 NPA."""
    if dpd <= 0:
        return Bucket.CURRENT
    if dpd <= 30:
        return Bucket.DPD_30
    if dpd <= 60:
        return Bucket.DPD_60
    if dpd <= 90:
        return Bucket.DPD_90
    return Bucket.NPA
