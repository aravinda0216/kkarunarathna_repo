"""Underwriting decision bands and reason codes (BR-06, BR-07, AC-04). Pure; no I/O."""

from collections.abc import Sequence

from src.types.enums import DecisionOutcome
from src.types.policy_document import Product
from src.types.underwriting import DecisionResult

SCORE_REJECT = "R-SCR-01"
SCORE_MANUAL_REVIEW = "R-SCR-02"
AUTO_APPROVE_OK = "A-OK-01"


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
