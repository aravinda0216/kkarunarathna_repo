"""AC-05 (E5-S4 AC1): income below the product minimum stores nothing."""

from decimal import Decimal

import pytest
from sqlalchemy import text
from sqlalchemy.orm import Session

from src.service.application_service import ApplicationService
from src.types.errors import PolicyViolationError
from src.types.money import Money
from src.types.policy_document import PolicyDocument
from tests.factories.intake import APPLICANT, command, seed_intake, table_counts
from tests.factories.policy import seed_policy_dict

pytestmark = pytest.mark.ac("AC-05")


def _minimums() -> list[tuple[str, Decimal]]:
    document = PolicyDocument.model_validate(seed_policy_dict())
    return [(product.code, product.min_monthly_income) for product in document.products]


@pytest.mark.parametrize(("product_code", "minimum"), _minimums())
def test_income_one_paisa_below_minimum_is_rejected_with_nothing_stored(
    session: Session, product_code: str, minimum: Decimal
) -> None:
    seed_intake(session)
    before = table_counts(session)
    audit_before = session.execute(text("SELECT COUNT(*) FROM audit_log")).scalar_one()
    history_before = session.execute(
        text("SELECT COUNT(*) FROM application_state_history")
    ).scalar_one()
    product = next(
        p
        for p in PolicyDocument.model_validate(seed_policy_dict()).products
        if p.code == product_code
    )

    with pytest.raises(PolicyViolationError) as raised:
        ApplicationService(session).submit(
            APPLICANT,
            command(
                product_code=product_code,
                amount=product.min_amount,
                declared_monthly_income=Money(minimum - Decimal("0.01")),
            ),
        )

    assert raised.value.reason_codes == ["R-INC-01"]
    assert table_counts(session) == before
    assert session.execute(text("SELECT COUNT(*) FROM audit_log")).scalar_one() == audit_before
    assert (
        session.execute(text("SELECT COUNT(*) FROM application_state_history")).scalar_one()
        == history_before
    )
