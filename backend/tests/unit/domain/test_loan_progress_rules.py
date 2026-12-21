from datetime import date
from decimal import Decimal

from src.domain.delinquency_rules import oldest_overdue_due_date, total_overdue
from src.domain.repayment_rules import (
    InstalmentProgress,
    is_settled,
    next_due_date,
    outstanding_interest,
)

D = Decimal


def inst(
    due: date,
    interest: str = "100.00",
    principal: str = "900.00",
    ip: str = "0.00",
    pp: str = "0.00",
) -> InstalmentProgress:
    return InstalmentProgress(due, D(interest), D(principal), D(ip), D(pp))


JAN, FEB, MAR = date(2027, 1, 10), date(2027, 2, 10), date(2027, 3, 10)


def test_is_settled() -> None:
    assert is_settled(inst(JAN, ip="100.00", pp="900.00"))
    assert is_settled(inst(JAN, ip="150.00", pp="900.00"))
    assert not is_settled(inst(JAN, ip="100.00", pp="899.99"))
    assert not is_settled(inst(JAN, ip="99.99", pp="900.00"))


def test_outstanding_interest_includes_due_date_itself() -> None:
    rows = [inst(JAN, ip="40.00"), inst(FEB), inst(MAR)]
    assert outstanding_interest(rows, FEB) == D("160.00")
    assert outstanding_interest(rows, date(2026, 1, 1)) == D("0.00")


def test_total_overdue_excludes_due_date_itself() -> None:
    rows = [inst(JAN, ip="100.00", pp="400.00"), inst(FEB), inst(MAR)]
    assert total_overdue(rows, FEB) == D("500.00")
    assert total_overdue(rows, MAR) == D("1500.00")
    assert total_overdue([], MAR) == D("0.00")


def test_next_due_date() -> None:
    rows = [inst(JAN, ip="100.00", pp="900.00"), inst(FEB), inst(MAR)]
    assert next_due_date(rows) == FEB
    assert next_due_date([inst(JAN, ip="100.00", pp="900.00")]) is None


def test_oldest_overdue_due_date() -> None:
    rows = [inst(JAN, ip="100.00", pp="900.00"), inst(FEB), inst(MAR)]
    assert oldest_overdue_due_date(rows, MAR) == FEB
    assert oldest_overdue_due_date(rows, FEB) is None
