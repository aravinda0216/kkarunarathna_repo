"""AC-07 (E7-S3 AC4, F156): every approved loan's schedule reconciles to the approved amount.

Cases are derived from the seed policy products (their amount and tenure limits and a mid
point), never hand-typed, so a policy change re-targets the test automatically.
"""

from decimal import Decimal
from typing import Any

import pytest
from sqlalchemy.orm import Session

from src.domain.repayment_rules import add_months, emi
from src.repository.schedule_repository import ScheduleRepository
from src.service.clock_service import ClockService
from src.service.loan_service import LoanService
from tests.factories.approval import make_docs_verified, seed_products
from tests.factories.documents import UNDERWRITER, seed_world

pytestmark = pytest.mark.ac("AC-07")

_CENT = Decimal("0.01")


def _cases() -> list[tuple[str, Decimal, int]]:
    cases: list[tuple[str, Decimal, int]] = []
    for product in seed_products():
        low, high = Decimal(product["min_amount"]), Decimal(product["max_amount"])
        middle = ((low + high) / 2 + Decimal("0.37")).quantize(_CENT)
        short, long = product["min_tenure_months"], product["max_tenure_months"]
        for amount, tenure in ((low, short), (high, long), (middle, (short + long) // 2)):
            cases.append((product["code"], amount, tenure))
    return cases


def _product(code: str) -> dict[str, Any]:
    return next(product for product in seed_products() if product["code"] == code)


@pytest.mark.parametrize(("product_code", "amount", "tenure"), _cases())
def test_ac07_schedule_sums_to_the_approved_amount(
    session: Session, product_code: str, amount: Decimal, tenure: int
) -> None:
    seed_world(session)
    business_date = ClockService(session).advance(17)
    product = _product(product_code)
    application = make_docs_verified(
        session,
        product_code=product_code,
        product_name=product["name"],
        amount=amount,
        tenure_months=tenure,
    )
    loan = LoanService(session).approve(application.id, UNDERWRITER)
    rows = ScheduleRepository(session).list_instalments(loan.id)
    rate = Decimal(product["annual_rate"])
    assert (loan.annual_rate, loan.emi) == (rate, emi(amount, rate, tenure))
    assert len(rows) == tenure
    assert sum(row.principal for row in rows) == loan.approved_amount == amount
    assert sum(row.principal + row.interest for row in rows) == loan.total_payable
    assert rows[0].due_date == add_months(business_date, 1)
    assert rows[-1].closing_balance == Decimal("0.00")
