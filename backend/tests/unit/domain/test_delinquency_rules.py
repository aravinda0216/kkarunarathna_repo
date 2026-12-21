"""BR-13 / E8-S1 AC1-AC2: days past due and delinquency buckets as pure domain rules."""

from datetime import date
from decimal import Decimal

import pytest

from src.domain.delinquency_rules import bucket_for, days_past_due
from src.domain.repayment_rules import InstalmentProgress
from src.types.enums import Bucket

D = Decimal


def progress(
    due: date, interest_paid: str = "0.00", principal_paid: str = "0.00"
) -> InstalmentProgress:
    return InstalmentProgress(
        due_date=due,
        interest=D("1000.00"),
        principal=D("7884.88"),
        interest_paid=D(interest_paid),
        principal_paid=D(principal_paid),
    )


@pytest.mark.parametrize(
    ("days", "bucket"),
    [
        (0, Bucket.CURRENT),
        (1, Bucket.DPD_30),
        (30, Bucket.DPD_30),
        (31, Bucket.DPD_60),
        (60, Bucket.DPD_60),
        (61, Bucket.DPD_90),
        (90, Bucket.DPD_90),
        (91, Bucket.NPA),
    ],
)
def test_bucket_boundaries(days: int, bucket: Bucket) -> None:
    assert bucket_for(days) is bucket


def test_negative_days_are_current() -> None:
    assert bucket_for(-5) is Bucket.CURRENT


def test_dpd_counts_from_the_oldest_unsettled_overdue_instalment() -> None:
    instalments = [progress(date(2027, 1, 31)), progress(date(2027, 2, 28))]
    assert days_past_due(instalments, date(2027, 3, 3)) == 31


def test_dpd_is_zero_when_due_today_or_settled() -> None:
    assert days_past_due([progress(date(2027, 3, 3))], date(2027, 3, 3)) == 0
    settled = progress(date(2027, 1, 31), interest_paid="1000.00", principal_paid="7884.88")
    assert days_past_due([settled], date(2027, 3, 3)) == 0


def test_interest_only_payment_still_leaves_the_instalment_overdue() -> None:
    partly = progress(date(2027, 1, 31), interest_paid="1000.00")
    assert days_past_due([partly], date(2027, 2, 2)) == 2
