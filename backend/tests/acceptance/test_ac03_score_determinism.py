"""AC-03 / SM-05 (E5-S4 AC5): identical inputs under one policy version decide identically."""

import pytest
from sqlalchemy import text
from sqlalchemy.orm import Session

from src.service.application_service import ApplicationService
from tests.factories.intake import APPLICANT, command, seed_intake

pytestmark = pytest.mark.ac("AC-03")

PANS = ["TRLPA0002K", "TRLPA0004K", "TRLPA0019K", "TRLPA0005K"]


@pytest.mark.parametrize("pan", PANS)
def test_identical_inputs_give_identical_score_outcome_and_reason_codes(
    session: Session, pan: str
) -> None:
    seed_intake(session)
    service = ApplicationService(session)
    first = service.submit(APPLICANT, command(pan=pan))
    second = service.submit(APPLICANT, command(pan=pan))
    assert first.id != second.id
    assert (first.state, first.latest_outcome, first.policy_version) == (
        second.state,
        second.latest_outcome,
        second.policy_version,
    )
    assert [r.code for r in first.decision.reason_codes] == [
        r.code for r in second.decision.reason_codes
    ]
    scores = session.execute(text("SELECT score, inputs FROM credit_scores ORDER BY id")).all()
    assert len(scores) == 2
    assert scores[0] == scores[1]
