"""Pure rules engine over a typed Product (BR-03, BR-06, BR-07). Fixed rule types only."""

from collections.abc import Sequence
from decimal import Decimal

from src.types.enums import DecisionOutcome
from src.types.policy_document import Product, RequiredDocument
from src.types.underwriting import DecisionResult

INCOME_BELOW_MINIMUM = "R-INC-01"
AGE_OUT_OF_RANGE = "R-AGE-01"
AMOUNT_OUT_OF_RANGE = "R-AMT-01"
TENURE_OUT_OF_RANGE = "R-TEN-01"
SCORE_REJECT = "R-SCR-01"
SCORE_MANUAL_REVIEW = "R-SCR-02"
AUTO_APPROVE_OK = "A-OK-01"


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


def decide(product: Product, hard_rule_codes: Sequence[str], score: int) -> DecisionResult:
    """Apply the decision bands; any hard-rule failure forces AUTO_REJECT."""
    score_rejected = score < product.auto_reject_score
    if hard_rule_codes or score_rejected:
        codes = list(dict.fromkeys(hard_rule_codes))
        if score_rejected:
            codes.append(SCORE_REJECT)
        return DecisionResult(outcome=DecisionOutcome.AUTO_REJECT, reason_codes=codes)
    if score >= product.auto_approve_score:
        return DecisionResult(outcome=DecisionOutcome.AUTO_APPROVE, reason_codes=[AUTO_APPROVE_OK])
    return DecisionResult(outcome=DecisionOutcome.MANUAL_REVIEW, reason_codes=[SCORE_MANUAL_REVIEW])


def checklist(product: Product) -> list[RequiredDocument]:
    """Return the product's required documents in policy order."""
    return list(product.required_documents)
