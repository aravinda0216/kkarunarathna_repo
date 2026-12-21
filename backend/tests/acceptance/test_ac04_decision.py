"""AC-04 / SM-04 (E5-S4 AC2): one SYSTEM decision, state path and policy pin per submission.

Covers all three automated outcomes end to end (service and HTTP API): AUTO_APPROVE,
MANUAL_REVIEW and AUTO_REJECT, each with reason codes from the pinned policy version.
"""

from datetime import date
from decimal import Decimal
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session

from src.repository.adapters.bureau_stub import BureauStub
from src.repository.decision_repository import DecisionRepository
from src.service.application_service import ApplicationService
from src.service.policy_service import PolicyService
from src.types.enums import ApplicationState, DecisionOutcome
from src.types.money import Money
from src.types.policy_document import PolicyDocument, Product, ReasonCode
from tests.factories.applications_api import APPLICANT_1, APPLICATIONS, submit
from tests.factories.intake import (
    APPLICANT,
    BUSINESS_DATE,
    POLICY_MANAGER,
    UNDERWRITER,
    command,
    seed_intake,
)
from tests.factories.policy import edited_policy
from tests.factories.underwriting_api import PERSONAL_MAX_TENURE

pytestmark = pytest.mark.ac("AC-04")


def test_valid_submission_is_pinned_to_the_active_version_and_walks_the_states(
    session: Session,
) -> None:
    seed_intake(session)
    PolicyService(session).publish(
        edited_policy(annual_rate="14.00"), "Rate change", POLICY_MANAGER
    )
    active = PolicyService(session).get_active()

    detail = ApplicationService(session).submit(APPLICANT, command())

    assert detail.policy_version == active.version == 2  # type: ignore[attr-defined]
    assert [entry.to_state for entry in detail.timeline] == [
        ApplicationState.SUBMITTED,
        ApplicationState.SCORED,
        ApplicationState.AUTO_APPROVED,
    ]
    assert str(detail.annual_rate) == "14.00"


def test_exactly_one_system_decision_with_outcome_reasons_and_version(session: Session) -> None:
    seed_intake(session)
    detail = ApplicationService(session).submit(APPLICANT, command())

    assert session.execute(text("SELECT COUNT(*) FROM decisions")).scalar_one() == 1
    (decision,) = DecisionRepository(session).list_for_application(detail.id)
    assert decision.decided_by == "SYSTEM"
    assert decision.decided_by_role is None
    assert decision.outcome == "AUTO_APPROVE"
    assert decision.reason_codes == ["A-OK-01"]
    assert decision.policy_version == detail.policy_version
    assert detail.decision.id == decision.id


# Bureau flags come from the SHA-256 of the PAN (BureauStub); each case re-checks them first.
CLEAN_PAN = "TRLPA0002K"  # no flags: 600 + income 150 + age 60 = 810
REVIEW_PAN = "TRLPA0004K"  # recent_delinquency only: 810 - 120 = 690
REJECT_PAN = "TRLPA0019K"  # prior_default + recent_delinquency: 810 - 320 = 490
_FLAGS = {
    CLEAN_PAN: (False, False, False),
    REVIEW_PAN: (False, True, False),
    REJECT_PAN: (True, True, False),
}
_PERSONAL = "PERSONAL"


def _pinned(session: Session, version: int) -> tuple[Product, dict[str, ReasonCode]]:
    """The PERSONAL product and the reason codes of policy `version`."""
    detail = PolicyService(session).get_version(version)
    document = PolicyDocument.model_validate(detail.model_dump()["document"])
    product = next(p for p in document.products if p.code == _PERSONAL)
    return product, {reason.code: reason for reason in document.reason_codes}


def _overrides(case: str, product: Product) -> dict[str, Any]:
    """Command overrides for `case`, with hard-rule breaches derived from the product."""
    if case == "manual_review_score_band":
        return {"pan": REVIEW_PAN}
    if case == "auto_reject_score_band":
        return {"pan": REJECT_PAN}
    if case == "auto_reject_hard_rule_only":
        return {"pan": CLEAN_PAN, "tenure_months": product.max_tenure_months + 1}
    if case == "auto_reject_hard_rules_and_score":
        age = product.min_age - 1  # birthday on 1 January has passed by the business date
        return {
            "pan": REJECT_PAN,
            "date_of_birth": date(BUSINESS_DATE.year - age, 1, 1),
            "amount": Money(product.max_amount + Decimal("0.01")),
        }
    raise ValueError(f"unknown case: {case}")


def _headers(client: TestClient, user_id: str) -> dict[str, str]:
    """Sign in through the real endpoint (the `sign_in_as` fixture lives in tests/api only)."""
    response = client.post("/api/v1/auth/sign-in", json={"user_id": user_id})
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['token']}"}


def _stored_score(session: Session, application_id: str) -> int:
    score: int = session.execute(
        text("SELECT score FROM credit_scores WHERE application_id = :id"), {"id": application_id}
    ).scalar_one()
    return score


@pytest.mark.parametrize(
    ("case", "state", "codes"),
    [
        ("manual_review_score_band", ApplicationState.MANUAL_REVIEW, ["R-SCR-02"]),
        ("auto_reject_score_band", ApplicationState.AUTO_REJECTED, ["R-SCR-01"]),
        ("auto_reject_hard_rule_only", ApplicationState.AUTO_REJECTED, ["R-TEN-01"]),
        (
            "auto_reject_hard_rules_and_score",
            ApplicationState.AUTO_REJECTED,
            ["R-AGE-01", "R-AMT-01", "R-SCR-01"],
        ),
    ],
    ids=[
        "manual_review_score_band",
        "auto_reject_score_band",
        "auto_reject_hard_rule_only",
        "auto_reject_hard_rules_and_score",
    ],
)
def test_non_approve_outcomes_end_to_end_with_pinned_reason_codes(
    session: Session, case: str, state: ApplicationState, codes: list[str]
) -> None:
    seed_intake(session)
    active = PolicyService(session).get_active()
    product, reason_codes = _pinned(session, active.version)  # type: ignore[attr-defined]
    overrides = _overrides(case, product)
    flags = BureauStub().lookup(overrides["pan"])
    assert (flags.prior_default, flags.recent_delinquency, flags.high_existing_emi) == _FLAGS[
        overrides["pan"]
    ]

    detail = ApplicationService(session).submit(APPLICANT, command(**overrides))

    outcome = (
        DecisionOutcome.MANUAL_REVIEW
        if state is ApplicationState.MANUAL_REVIEW
        else DecisionOutcome.AUTO_REJECT
    )
    score = _stored_score(session, detail.id)
    if case == "manual_review_score_band":
        assert product.auto_reject_score <= score < product.auto_approve_score
    elif case == "auto_reject_hard_rule_only":
        assert score >= product.auto_approve_score
    else:
        assert score < product.auto_reject_score
    assert detail.state is state
    assert [entry.to_state for entry in detail.timeline] == [
        ApplicationState.SUBMITTED,
        ApplicationState.SCORED,
        state,
    ]
    assert session.execute(text("SELECT COUNT(*) FROM decisions")).scalar_one() == 1
    (decision,) = DecisionRepository(session).list_for_application(detail.id)
    assert (decision.decided_by, decision.decided_by_role) == ("SYSTEM", None)
    assert decision.outcome == outcome.value
    assert decision.reason_codes == codes
    assert set(decision.reason_codes) <= set(reason_codes)
    assert decision.policy_version == detail.policy_version == active.version  # type: ignore[attr-defined]
    assert detail.latest_outcome is outcome
    assert detail.decision.id == decision.id
    assert [reason.code for reason in detail.decision.reason_codes] == codes


def test_band_thresholds_come_from_the_pinned_version(session: Session) -> None:
    seed_intake(session)
    v1_product, _ = _pinned(session, 1)
    raised = v1_product.auto_approve_score + 70
    PolicyService(session).publish(
        edited_policy(auto_approve_score=raised), "Raise approve cut-off", POLICY_MANAGER
    )
    product, reason_codes = _pinned(session, 2)
    assert product.auto_approve_score == raised

    detail = ApplicationService(session).submit(APPLICANT, command(pan=CLEAN_PAN))

    score = _stored_score(session, detail.id)
    assert v1_product.auto_approve_score <= score < product.auto_approve_score
    (decision,) = DecisionRepository(session).list_for_application(detail.id)
    assert detail.policy_version == decision.policy_version == 2
    assert (decision.decided_by, decision.outcome) == ("SYSTEM", "MANUAL_REVIEW")
    assert decision.reason_codes == ["R-SCR-02"]
    assert set(decision.reason_codes) <= set(reason_codes)
    assert detail.state is ApplicationState.MANUAL_REVIEW


@pytest.mark.parametrize(
    ("overrides", "state", "outcome", "codes"),
    [
        ({"pan": REVIEW_PAN}, "MANUAL_REVIEW", "MANUAL_REVIEW", ["R-SCR-02"]),
        ({"pan": REJECT_PAN}, "AUTO_REJECTED", "AUTO_REJECT", ["R-SCR-01"]),
        (
            {"pan": CLEAN_PAN, "tenure_months": PERSONAL_MAX_TENURE + 1},
            "AUTO_REJECTED",
            "AUTO_REJECT",
            ["R-TEN-01"],
        ),
    ],
    ids=["manual_review", "auto_reject_score", "auto_reject_hard_rule"],
)
def test_api_shows_non_approve_outcomes_with_pinned_reason_codes(
    client: TestClient,
    overrides: dict[str, Any],
    state: str,
    outcome: str,
    codes: list[str],
) -> None:
    active = client.get(
        "/api/v1/policies/active", headers=_headers(client, POLICY_MANAGER.user_id)
    ).json()
    messages = {r["code"]: r["customer_message"] for r in active["document"]["reason_codes"]}

    created = submit(client, _headers(client, APPLICANT_1), **overrides)

    for reader in (APPLICANT_1, UNDERWRITER.user_id):
        response = client.get(f"{APPLICATIONS}/{created['id']}", headers=_headers(client, reader))
        assert response.status_code == 200
        body = response.json()
        assert (body["state"], body["latest_outcome"]) == (state, outcome)
        assert body["policy_version"] == active["version"]
        assert len(body["decisions"]) == 1
        decision = body["decision"]
        assert body["decisions"][0]["id"] == decision["id"]
        assert (decision["decided_by"], decision["outcome"]) == ("SYSTEM", outcome)
        assert [r["code"] for r in decision["reason_codes"]] == codes
        assert set(codes) <= set(messages)
        assert decision["customer_messages"] == [messages[code] for code in codes]
        assert decision["policy_version"] == active["version"]
