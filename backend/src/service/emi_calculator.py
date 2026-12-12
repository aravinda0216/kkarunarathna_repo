"""Pure Decimal EMI calculator and repayment schedule builder (BR-09, BR-20, NFR-01)."""

import calendar
from datetime import date
from decimal import ROUND_HALF_UP, Decimal, localcontext

from src.types.lending import ScheduleLine
from src.types.money import Money

_PRECISION = 50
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
