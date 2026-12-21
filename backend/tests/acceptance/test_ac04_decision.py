"""AC-04 / SM-04 (E5-S4 AC2): one SYSTEM decision, state path and policy pin per submission."""

import pytest
from sqlalchemy import text
from sqlalchemy.orm import Session

from src.repository.decision_repository import DecisionRepository
from src.service.application_service import ApplicationService
from src.service.policy_service import PolicyService
from src.types.enums import ApplicationState
from tests.factories.intake import APPLICANT, POLICY_MANAGER, command, seed_intake
from tests.factories.policy import edited_policy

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
