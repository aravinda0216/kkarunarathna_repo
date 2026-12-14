"""E5-S4 ApplicationService.submit: intake orchestration, pinned policy and write ordering."""

from datetime import date
from decimal import Decimal

import pytest
from sqlalchemy import text
from sqlalchemy.orm import Session

from src.repository.application_repository import ApplicationRepository
from src.repository.decision_repository import DecisionRepository
from src.repository.models.application import Application
from src.service.application_service import ApplicationService, _identity
from src.types.enums import ApplicationState, AuditAction, DecisionOutcome
from src.types.errors import PolicyViolationError, ValidationError
from src.types.money import Money
from tests.factories.intake import (
    APPLICANT,
    BUSINESS_DATE,
    UNDERWRITER,
    command,
    seed_intake,
    table_counts,
)

APPROVE_PAN = "TRLPA0002K"  # no bureau flags, income 120000 -> score 810
REVIEW_PAN = "TRLPA0004K"  # recent delinquency -> score 690
REJECT_PAN = "TRLPA0019K"  # default + delinquency -> score 490


@pytest.fixture
def service(session: Session) -> ApplicationService:
    seed_intake(session)
    return ApplicationService(session)


def _stored(session: Session, application_id: str) -> Application:
    application = ApplicationRepository(session).get(application_id)
    assert application is not None
    return application


@pytest.mark.parametrize(
    ("pan", "state", "outcome", "reasons"),
    [
        (APPROVE_PAN, ApplicationState.AUTO_APPROVED, DecisionOutcome.AUTO_APPROVE, ["A-OK-01"]),
        (REVIEW_PAN, ApplicationState.MANUAL_REVIEW, DecisionOutcome.MANUAL_REVIEW, ["R-SCR-02"]),
        (REJECT_PAN, ApplicationState.AUTO_REJECTED, DecisionOutcome.AUTO_REJECT, ["R-SCR-01"]),
    ],
)
def test_each_outcome_band_walks_submitted_scored_outcome(
    service: ApplicationService,
    session: Session,
    pan: str,
    state: ApplicationState,
    outcome: DecisionOutcome,
    reasons: list[str],
) -> None:
    detail = service.submit(APPLICANT, command(pan=pan))
    assert detail.state is state
    assert [(t.from_state, t.to_state) for t in detail.timeline] == [
        (None, ApplicationState.SUBMITTED),
        (ApplicationState.SUBMITTED, ApplicationState.SCORED),
        (ApplicationState.SCORED, state),
    ]
    decisions = DecisionRepository(session).list_for_application(detail.id)
    assert len(decisions) == 1
    only = decisions[0]
    assert (only.outcome, only.reason_codes, only.decided_by, only.decided_by_role) == (
        outcome.value,
        reasons,
        "SYSTEM",
        None,
    )
    assert only.policy_version == 1
    assert detail.latest_outcome is outcome


def test_hard_rule_failure_forces_reject_with_its_reason_code(
    service: ApplicationService,
) -> None:
    detail = service.submit(APPLICANT, command(tenure_months=120))
    assert detail.state is ApplicationState.AUTO_REJECTED
    assert [reason.code for reason in detail.decision.reason_codes] == ["R-TEN-01"]


def test_stores_masked_identifiers_and_hash_never_raw(
    service: ApplicationService, session: Session
) -> None:
    detail = service.submit(APPLICANT, command(pan="trlpa0002k", aadhaar="8000 0000 0101"))
    row = _stored(session, detail.id)
    assert (row.pan_masked, row.aadhaar_masked) == ("XXXXX0002X", "XXXX XXXX 0101")
    assert len(row.pan_sha256) == 64
    dumped = " ".join(str(value) for value in vars(row).values())
    assert "TRLPA0002K" not in dumped.upper()
    assert "800000000101" not in dumped
    assert "TRLPA0002K" not in repr(command())


def test_age_counts_whole_years_on_the_business_date(
    service: ApplicationService, session: Session
) -> None:
    before_birthday = service.submit(APPLICANT, command(date_of_birth=date(1986, 12, 13)))
    on_birthday = service.submit(APPLICANT, command(date_of_birth=date(1986, 12, 12)))
    assert _stored(session, before_birthday.id).age_at_submission == 39
    assert _stored(session, on_birthday.id).age_at_submission == 40
    assert on_birthday.submitted_business_date == BUSINESS_DATE


def test_stores_bureau_report_score_and_one_audit_entry(
    service: ApplicationService, session: Session
) -> None:
    detail = service.submit(APPLICANT, command(pan=REVIEW_PAN))
    score, flags = session.execute(
        text(
            "SELECT s.score, b.recent_delinquency FROM credit_scores s "
            "JOIN bureau_reports b ON b.application_id = s.application_id "
            "WHERE s.application_id = :id"
        ),
        {"id": detail.id},
    ).one()
    assert (score, bool(flags)) == (690, True)
    audit = session.execute(text("SELECT action, entity_id, summary, changes FROM audit_log")).all()
    assert [(row.action, row.entity_id) for row in audit] == [
        (AuditAction.APPLICATION_SUBMITTED.value, detail.id)
    ]
    assert "TRLPA" not in audit[0].summary + str(audit[0].changes)
    assert "120000" not in audit[0].summary + str(audit[0].changes)


def test_response_is_the_applicant_redacted_detail(service: ApplicationService) -> None:
    detail = service.submit(APPLICANT, command())
    assert (detail.score, detail.bureau_flags, detail.override, detail.loan_id) == (
        None,
        None,
        None,
        None,
    )
    assert detail.applicant_name == "Asha Verma"
    assert detail.annual_rate == Decimal("13.50")
    assert detail.decision.reason_codes[0].internal_description is None


def test_unknown_product_is_a_validation_error_and_writes_nothing(
    service: ApplicationService, session: Session
) -> None:
    before = table_counts(session)
    with pytest.raises(ValidationError) as raised:
        service.submit(APPLICANT, command(product_code="MORTGAGE"))
    assert raised.value.errors[0]["field"] == "product_code"
    assert "MORTGAGE" not in str(raised.value.errors)
    assert table_counts(session) == before


@pytest.mark.parametrize(("pan", "aadhaar"), [("NOTAPAN", "800000000101"), ("TRLPA0002K", "12345")])
def test_malformed_identifiers_are_rejected_without_echo(
    service: ApplicationService, session: Session, pan: str, aadhaar: str
) -> None:
    before = table_counts(session)
    with pytest.raises(ValidationError) as raised:
        service.submit(APPLICANT, command(pan=pan, aadhaar=aadhaar))
    assert pan not in str(raised.value.errors)
    assert aadhaar not in str(raised.value.errors)
    assert table_counts(session) == before


def test_income_at_exactly_the_minimum_is_accepted(service: ApplicationService) -> None:
    detail = service.submit(APPLICANT, command(declared_monthly_income=Money("25000.00")))
    assert detail.state in {ApplicationState.AUTO_REJECTED, ApplicationState.MANUAL_REVIEW}


def test_income_below_minimum_raises_before_any_write(
    service: ApplicationService, session: Session
) -> None:
    before = table_counts(session)
    audits = session.execute(text("SELECT COUNT(*) FROM audit_log")).scalar_one()
    with pytest.raises(PolicyViolationError) as raised:
        service.submit(APPLICANT, command(declared_monthly_income=Money("24999.99")))
    assert raised.value.reason_codes == ["R-INC-01"]
    assert table_counts(session) == before
    assert session.execute(text("SELECT COUNT(*) FROM audit_log")).scalar_one() == audits
    assert ApplicationRepository(session).list() == []


def test_staff_view_of_a_fresh_submission_has_score_and_flags(
    service: ApplicationService, session: Session
) -> None:
    from src.service.application_query_service import ApplicationQueryService

    created = service.submit(APPLICANT, command(pan=APPROVE_PAN))
    staff = ApplicationQueryService(session).get(created.id, UNDERWRITER)
    assert staff.score == 810
    assert staff.bureau_flags is not None


def test_internal_identity_repr_shows_only_masked_identifiers() -> None:
    rendered = repr(_identity(command(pan="trlpa0002k", aadhaar="8000-0000-0101")))
    assert "TRLPA0002K" not in rendered.upper()
    assert "800000000101" not in rendered.replace("-", "").replace(" ", "")
    assert "XXXXX0002X" in rendered
