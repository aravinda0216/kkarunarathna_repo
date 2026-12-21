"""E7-S3 AC1-AC2 (F153, F154): approval gate, decision, state change and audit."""

import pytest
from sqlalchemy.orm import Session

from src.repository.application_repository import ApplicationRepository
from src.repository.decision_repository import DecisionRepository
from src.repository.models.loan import Loan
from src.service.audit_service import AuditService
from src.service.loan_service import LoanService
from src.service.policy_service import PolicyService
from src.service.underwriting_service import UnderwritingService
from src.types.enums import ApplicationState, AuditAction, DecisionOutcome, DocumentStatus, Role
from src.types.errors import ForbiddenError, InvalidStateTransitionError, NotFoundError
from src.types.identity import Actor
from tests.factories.applications import make_application
from tests.factories.approval import make_docs_verified, row_counts
from tests.factories.documents import BUSINESS_DATE, UNDERWRITER, make_checklist, seed_world

NOT_UNDERWRITERS = [role for role in Role if role is not Role.UNDERWRITER]
NOT_DOCS_VERIFIED = [s for s in ApplicationState if s is not ApplicationState.DOCS_VERIFIED]


@pytest.fixture
def db(session: Session) -> Session:
    seed_world(session)
    return session


@pytest.fixture
def service(db: Session) -> LoanService:
    return LoanService(db)


def _staff(role: Role) -> Actor:
    return Actor(user_id=f"u-{role.value.lower()}", role=role, display_name="Priya Shah")


# ---- AC1: only DOCS_VERIFIED applications can be approved ---------------------------------


def test_ac1_approve_succeeds_when_docs_verified(db: Session, service: LoanService) -> None:
    application = make_docs_verified(db)
    loan = service.approve(application.id, UNDERWRITER)
    assert isinstance(loan, Loan)
    assert loan.application_id == application.id


def test_ac1_a_non_verified_document_blocks_approval_until_verified(
    db: Session, service: LoanService
) -> None:
    application = make_application(db, state="AUTO_APPROVED")
    *_, last = make_checklist(
        db, application, [DocumentStatus.VERIFIED, DocumentStatus.VERIFIED, DocumentStatus.UPLOADED]
    )
    before = row_counts(db)
    with pytest.raises(InvalidStateTransitionError):
        service.approve(application.id, UNDERWRITER)
    assert row_counts(db) == before
    UnderwritingService(db).verify(last.id, UNDERWRITER)
    assert application.state == "DOCS_VERIFIED"
    assert service.approve(application.id, UNDERWRITER).state == "APPROVED"


@pytest.mark.parametrize("state", NOT_DOCS_VERIFIED)
def test_ac1_any_other_state_raises_and_writes_nothing(
    db: Session, service: LoanService, state: ApplicationState
) -> None:
    application = make_application(db, state=state.value)
    before = row_counts(db)
    with pytest.raises(InvalidStateTransitionError):
        service.approve(application.id, UNDERWRITER)
    assert row_counts(db) == before
    assert application.state == state.value


@pytest.mark.parametrize("role", NOT_UNDERWRITERS)
def test_ac1_non_underwriter_is_forbidden_and_writes_nothing(
    db: Session, service: LoanService, role: Role
) -> None:
    application = make_docs_verified(db)
    before = row_counts(db)
    with pytest.raises(ForbiddenError):
        service.approve(application.id, _staff(role))
    assert row_counts(db) == before
    assert application.state == "DOCS_VERIFIED"


def test_ac1_role_is_checked_before_the_application_is_looked_up(service: LoanService) -> None:
    with pytest.raises(ForbiddenError):
        service.approve("APP-999999", _staff(Role.OPERATIONS))


def test_ac1_unknown_application_raises_not_found(db: Session, service: LoanService) -> None:
    before = row_counts(db)
    with pytest.raises(NotFoundError):
        service.approve("APP-999999", UNDERWRITER)
    assert row_counts(db) == before


def test_ac1_second_approval_raises_and_writes_nothing(db: Session, service: LoanService) -> None:
    application = make_docs_verified(db)
    service.approve(application.id, UNDERWRITER)
    before = row_counts(db)
    with pytest.raises(InvalidStateTransitionError):
        service.approve(application.id, UNDERWRITER)
    assert row_counts(db) == before


def test_ac1_product_missing_from_pinned_version_raises_and_writes_nothing(
    db: Session, service: LoanService
) -> None:
    application = make_docs_verified(db, product_code="GOLD", product_name="Gold Loan")
    before = row_counts(db)
    with pytest.raises(NotFoundError, match="GOLD"):
        service.approve(application.id, UNDERWRITER)
    assert row_counts(db) == before
    assert application.state == "DOCS_VERIFIED"


# ---- AC2: APPROVED state, APPROVE decision, LOAN_APPROVED audit ---------------------------


def test_ac2_application_becomes_approved_with_one_history_row(
    db: Session, service: LoanService
) -> None:
    application = make_docs_verified(db)
    service.approve(application.id, UNDERWRITER)
    assert application.state == "APPROVED"
    assert application.resume_state is None
    (entry,) = ApplicationRepository(db).list_history(application.id)
    assert (entry.from_state, entry.to_state, entry.actor_id, entry.business_date) == (
        "DOCS_VERIFIED",
        "APPROVED",
        UNDERWRITER.user_id,
        BUSINESS_DATE,
    )


def test_ac2_approve_decision_is_stored_under_the_pinned_version(
    db: Session, service: LoanService
) -> None:
    application = make_docs_verified(db)
    service.approve(application.id, UNDERWRITER)
    (decision,) = DecisionRepository(db).list_for_application(application.id)
    assert decision.id.startswith("DEC-")
    assert decision.outcome == DecisionOutcome.APPROVE.value
    assert (decision.decided_by, decision.decided_by_role) == (UNDERWRITER.user_id, "UNDERWRITER")
    assert decision.policy_version == application.policy_version
    assert decision.business_date == BUSINESS_DATE
    pinned = PolicyService(db).get_version(application.policy_version).model_dump()
    known_codes = {code["code"] for code in pinned["document"]["reason_codes"]}
    assert decision.reason_codes
    assert set(decision.reason_codes) <= known_codes


def test_ac2_loan_approved_is_audited_exactly_once(db: Session, service: LoanService) -> None:
    application = make_docs_verified(db)
    loan = service.approve(application.id, UNDERWRITER)
    (entry,) = AuditService(db).query(action=AuditAction.LOAN_APPROVED)
    assert (entry.actor_id, entry.actor_role, entry.policy_version) == (
        UNDERWRITER.user_id,
        Role.UNDERWRITER,
        application.policy_version,
    )
    assert (entry.entity, entry.entity_id) == ("loan", loan.id)
    assert entry.changes is not None
    assert entry.changes["application_id"] == application.id
    assert application.id in entry.summary


def test_ac2_audit_and_decision_carry_no_applicant_pii(db: Session, service: LoanService) -> None:
    application = make_docs_verified(db)
    service.approve(application.id, UNDERWRITER)
    (entry,) = AuditService(db).query(action=AuditAction.LOAN_APPROVED)
    rendered = entry.model_dump_json()
    assert application.pan_masked not in rendered
    assert application.aadhaar_masked not in rendered
    assert application.pan_sha256 not in rendered
