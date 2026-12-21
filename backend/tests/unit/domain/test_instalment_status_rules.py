"""AMD-003 payment_status / overdue derivation and the payoff amount (E7-S4)."""

from datetime import date
from decimal import Decimal

import pytest
from src.domain.repayment_rules import is_overdue, payment_status, payoff_amount

from src.types.enums import PaymentStatus
from tests.unit.domain.test_loan_progress_rules import FEB, JAN, MAR, inst

D = Decimal


@pytest.mark.parametrize(
    ("ip", "pp", "expected"),
    [
        ("100.00", "900.00", PaymentStatus.PAID),
        ("150.00", "900.00", PaymentStatus.PAID),
        ("0.00", "0.00", PaymentStatus.UNPAID),
        ("0.01", "0.00", PaymentStatus.PARTIALLY_PAID),
        ("0.00", "0.01", PaymentStatus.PARTIALLY_PAID),
        ("100.00", "899.99", PaymentStatus.PARTIALLY_PAID),
        # an overpaid component never covers the other one (AMD-002)
        ("0.00", "1000.00", PaymentStatus.PARTIALLY_PAID),
    ],
)
def test_payment_status(ip: str, pp: str, expected: PaymentStatus) -> None:
    assert payment_status(inst(JAN, ip=ip, pp=pp)) is expected


def test_overdue_needs_unsettled_and_strictly_past_due() -> None:
    unpaid = inst(JAN)
    assert is_overdue(unpaid, date(2027, 1, 11))
    assert not is_overdue(unpaid, JAN)  # due today is not overdue
    assert not is_overdue(unpaid, date(2027, 1, 9))
    assert not is_overdue(inst(JAN, ip="100.00", pp="900.00"), date(2027, 2, 1))
    assert is_overdue(inst(JAN, ip="100.00", pp="10.00"), date(2027, 2, 1))


def test_payoff_adds_interest_of_next_not_yet_due_instalment() -> None:
    rows = [inst(JAN), inst(FEB, interest="80.00", ip="30.00"), inst(MAR, interest="60.00")]
    assert payoff_amount(D("1800.00"), D("100.00"), rows, JAN) == D("1950.00")


def test_payoff_skips_settled_future_instalments_and_handles_none_left() -> None:
    prepaid = inst(FEB, ip="100.00", pp="900.00")
    rows = [inst(JAN), prepaid, inst(MAR, interest="60.00")]
    assert payoff_amount(D("900.00"), D("0.00"), rows, JAN) == D("960.00")
    assert payoff_amount(D("900.00"), D("100.00"), [inst(JAN)], MAR) == D("1000.00")
    assert payoff_amount(D("0.00"), D("0.00"), [], JAN) == D("0.00")
