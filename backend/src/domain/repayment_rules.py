"""Repayment rules: EMI and schedule (BR-09, BR-20), instalment status (AMD-002, AMD-003),
balances (data-models 6) and interest-first allocation (BR-12). Pure Decimal (NFR-01)."""

import calendar
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from decimal import ROUND_HALF_UP, Decimal, localcontext

from src.types.enums import PaymentStatus
from src.types.errors import ValidationError
from src.types.lending import Allocation, InstalmentAllocation, ScheduleLine
from src.types.money import Money

_PRECISION = 50
_ZERO = Decimal("0.00")
_CENT = Decimal("0.01")
_TWELVE = Decimal(12)
_HUNDRED = Decimal(100)


def _monthly_rate(annual_rate: Decimal) -> Decimal:
    return annual_rate / _TWELVE / _HUNDRED


def _round_money(value: Decimal) -> Money:
    return Money(value.quantize(_CENT, rounding=ROUND_HALF_UP))


def _validate(principal: Decimal, annual_rate: Decimal, tenure: int) -> None:
    if principal <= 0:
        raise ValueError("principal must be greater than 0")
    if annual_rate <= 0:
        raise ValueError("annual_rate must be greater than 0")
    if tenure < 1:
        raise ValueError("tenure must be at least 1 month")


def emi(principal: Decimal, annual_rate: Decimal, tenure: int) -> Money:
    """EMI = P*r*(1+r)^n / ((1+r)^n - 1) with r = annual_rate / 12 / 100, ROUND_HALF_UP."""
    _validate(principal, annual_rate, tenure)
    with localcontext() as ctx:
        ctx.prec = _PRECISION
        r = _monthly_rate(annual_rate)
        growth = (1 + r) ** tenure
        return _round_money(principal * r * growth / (growth - 1))


def add_months(anchor: date, months: int) -> date:
    """Anchor date plus calendar months, clamped to the target month's last day."""
    index = anchor.month - 1 + months
    year, month = anchor.year + index // 12, index % 12 + 1
    return date(year, month, min(anchor.day, calendar.monthrange(year, month)[1]))


def build_schedule(
    principal: Decimal, annual_rate: Decimal, tenure: int, approval_date: date
) -> list[ScheduleLine]:
    """Instalments 1..tenure; the final one absorbs rounding so the balance closes at 0.00."""
    instalment = emi(principal, annual_rate, tenure)
    with localcontext() as ctx:
        ctx.prec = _PRECISION
        r = _monthly_rate(annual_rate)
        lines: list[ScheduleLine] = []
        opening = Money(principal)
        for number in range(1, tenure + 1):
            interest = _round_money(opening * r)
            if number == tenure:
                principal_part = opening
                payment = Money(principal_part + interest)
            else:
                payment = instalment
                principal_part = Money(payment - interest)
            closing = Money(opening - principal_part)
            lines.append(
                ScheduleLine(
                    instalment_no=number,
                    due_date=add_months(approval_date, number),
                    opening_balance=opening,
                    emi=payment,
                    principal=principal_part,
                    interest=interest,
                    closing_balance=closing,
                )
            )
            opening = closing
    return lines


# ---- Instalment status and balances (AMD-002, AMD-003, data-models 6) -------------------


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


def outstanding_interest(instalments: Iterable[InstalmentProgress], as_of: date) -> Decimal:
    """Unpaid interest over instalments with due_date <= as_of."""
    return sum(
        (max(i.interest - i.interest_paid, _ZERO) for i in instalments if i.due_date <= as_of),
        _ZERO,
    )


def next_due_date(instalments: Iterable[InstalmentProgress]) -> date | None:
    """Due date of the oldest unpaid instalment, or None when everything is settled."""
    return min((i.due_date for i in instalments if not is_settled(i)), default=None)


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


# ---- Interest-first allocation (BR-12, E8-S3) -------------------------------------------


@dataclass
class AllocationSlot:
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

    def pay_interest(self, slot: AllocationSlot) -> None:
        take = min(self.left, slot.interest_left)
        slot.interest_left -= take
        slot.interest_paid += take
        self.left -= take

    def pay_principal(self, slot: AllocationSlot) -> Decimal:
        take = min(self.left, slot.principal_left)
        slot.principal_left -= take
        slot.principal_paid += take
        self.left -= take
        return take


def validate_repayment_amount(amount: Decimal) -> None:
    """Positive, finite, at most 2 decimal places; nothing is rounded silently."""
    if isinstance(amount, bool) or not isinstance(amount, Decimal) or not amount.is_finite():
        raise ValidationError("Amount must be a decimal number")
    if amount <= _ZERO:
        raise ValidationError("Amount must be greater than zero")
    if amount != amount.quantize(_CENT):
        raise ValidationError("Amount must have at most 2 decimal places")


def allocate(slots: list[AllocationSlot], amount: Decimal, business_date: date) -> Allocation:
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
