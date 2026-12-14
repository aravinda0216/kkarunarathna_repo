from datetime import date
from decimal import Decimal

from hypothesis import given, seed, settings
from hypothesis import strategies as st

from src.service.emi_calculator import build_schedule

principals = st.integers(min_value=5_000_000, max_value=250_000_000).map(
    lambda cents: Decimal(cents).scaleb(-2)
)
rates = st.integers(min_value=500, max_value=2400).map(lambda c: Decimal(c).scaleb(-2))
tenures = st.integers(min_value=12, max_value=120)


@seed(20261212)
@settings(max_examples=1000, deadline=None, derandomize=True, database=None)
@given(principals, rates, tenures)
def test_schedule_reconciles_exactly(principal: Decimal, rate: Decimal, tenure: int) -> None:
    rows = build_schedule(principal, rate, tenure, date(2027, 1, 31))
    assert len(rows) == tenure
    assert sum(r.principal for r in rows) == principal
    assert sum(r.principal + r.interest for r in rows) == sum(r.emi for r in rows)
    assert all(r.closing_balance >= 0 for r in rows)
    assert rows[-1].closing_balance == Decimal("0.00")
