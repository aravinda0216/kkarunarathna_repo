"""Eligibility rules over a typed Product (BR-03, BR-04, BR-06 hard rules). Fixed rule types only.

Thresholds always come from the product in the application's pinned policy version.
"""

from decimal import Decimal

from src.types.policy_document import Product, RequiredDocument

INCOME_BELOW_MINIMUM = "R-INC-01"
AGE_OUT_OF_RANGE = "R-AGE-01"
AMOUNT_OUT_OF_RANGE = "R-AMT-01"
TENURE_OUT_OF_RANGE = "R-TEN-01"


def check_income(product: Product, income: Decimal) -> list[str]:
    """Return R-INC-01 when income is strictly below the product minimum."""
    return [INCOME_BELOW_MINIMUM] if income < product.min_monthly_income else []


def hard_rules(product: Product, age: int, amount: Decimal, tenure_months: int) -> list[str]:
    """Return one code per inclusive range check (age, amount, tenure) that fails."""
    codes: list[str] = []
    if not product.min_age <= age <= product.max_age:
        codes.append(AGE_OUT_OF_RANGE)
    if not product.min_amount <= amount <= product.max_amount:
        codes.append(AMOUNT_OUT_OF_RANGE)
    if not product.min_tenure_months <= tenure_months <= product.max_tenure_months:
        codes.append(TENURE_OUT_OF_RANGE)
    return codes


def checklist(product: Product) -> list[RequiredDocument]:
    """Return the product's required documents in policy order."""
    return list(product.required_documents)
