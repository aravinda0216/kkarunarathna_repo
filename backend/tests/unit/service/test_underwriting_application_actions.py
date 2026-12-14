"""E6-S1 AC4-AC5 (F122-F127): re-upload request and application rejection."""

import pytest
from sqlalchemy.orm import Session

from src.repository.decision_repository import DecisionRepository
from src.service.audit_service import AuditService
from src.service.underwriting_service import UnderwritingService
from src.types.enums import ApplicationState, AuditAction, DocumentStatus, Role
from src.types.errors import (
    InvalidStateTransitionError,
    NotFoundError,
    ValidationError,
)
from src.types.identity import Actor
from tests.factories.applications import make_application
from tests.factories.documents import (
    REVIEW_STATES,
    UNDERWRITER,
    add_old_policy_without_reason_code,
    make_checklist,
    make_docs_pending,
    seed_world,
)

PENDING = DocumentStatus.PENDING
UPLOADED = DocumentStatus.UPLOADED
VERIFIED = DocumentStatus.VERIFIED
REJECTED = DocumentStatus.REJECTED
NOT_UNDERWRITERS = [r for r in Role if r is not Role.UNDERWRITER]
REJECT_STATES = [
    ApplicationState.MANUAL_REVIEW,
    ApplicationState.AUTO_APPROVED,
    ApplicationState.OVERRIDDEN,
    ApplicationState.DOCS_PENDING,
    ApplicationState.DOCS_VERIFIED,
]


@pytest.fixture
def db(session: Session) -> Session:
    seed_world(session)
    return session


@pytest.fixture
def service(db: Session) -> UnderwritingService:
    return UnderwritingService(db)


def _as(role: Role) -> Actor:
    return Actor(user_id="u-underwriter", role=role, display_name="Someone")


# ---- AC4: request re-upload -----------------------------------------------------------


@pytest.mark.parametrize("state", REVIEW_STATES)
def test_request_reupload_moves_to_docs_pending_and_audits(
    db: Session, service: UnderwritingService, state: str
) -> None:
    application = make_application(db, state=state)
    make_checklist(db, application, [VERIFIED, REJECTED])
    result = service.request_reupload(application.id, UNDERWRITER, "Please rescan")
    assert (result.state, result.resume_state) == ("DOCS_PENDING", state)
    (entry,) = AuditService(db).query(action=AuditAction.REUPLOAD_REQUESTED)
    assert (entry.actor_id, entry.entity_id, entry.policy_version) == (
        UNDERWRITER.user_id,
        application.id,
        1,
    )
    assert "Please rescan" in entry.summary


def test_request_reupload_comment_is_optional(db: Session, service: UnderwritingService) -> None:
    application = make_application(db, state="AUTO_APPROVED")
    make_checklist(db, application, [REJECTED])
    service.request_reupload(application.id, UNDERWRITER)
    (entry,) = AuditService(db).query(action=AuditAction.REUPLOAD_REQUESTED)
    assert entry.summary == "Re-upload requested"


@pytest.mark.parametrize("status", [PENDING, UPLOADED, VERIFIED])
def test_request_reupload_needs_a_rejected_document(
    db: Session, service: UnderwritingService, status: DocumentStatus
) -> None:
    application = make_application(db, state="MANUAL_REVIEW")
    make_checklist(db, application, [status, VERIFIED])
    with pytest.raises(InvalidStateTransitionError):
        service.request_reupload(application.id, UNDERWRITER)
    assert application.state == "MANUAL_REVIEW"
    assert AuditService(db).count() == 0


@pytest.mark.parametrize("state", [s for s in ApplicationState if s.value not in REVIEW_STATES])
def test_request_reupload_is_refused_in_every_other_state(
    db: Session, service: UnderwritingService, state: ApplicationState
) -> None:
    application = make_application(db, state=state.value)
    make_checklist(db, application, [REJECTED])
    with pytest.raises(InvalidStateTransitionError):
        service.request_reupload(application.id, UNDERWRITER)
    assert application.state == state.value
    assert application.resume_state is None
    assert AuditService(db).count() == 0


def test_request_reupload_for_unknown_application(service: UnderwritingService) -> None:
    with pytest.raises(NotFoundError):
        service.request_reupload("APP-999999", UNDERWRITER)


# ---- AC5: reject application -----------------------------------------------------------


@pytest.mark.parametrize("state", REJECT_STATES)
def test_reject_application_records_decision_and_audit(
    db: Session, service: UnderwritingService, state: ApplicationState
) -> None:
    application = make_application(db, state=state.value, resume_state=None)
    result = service.reject_application(
        application.id, "R-DOC-01", "  Two documents failed verification ", UNDERWRITER
    )
    assert result.state == "REJECTED"
    (decision,) = DecisionRepository(db).list_for_application(application.id)
    assert (decision.outcome, decision.reason_codes, decision.policy_version) == (
        "REJECT",
        ["R-DOC-01"],
        1,
    )
    assert (decision.decided_by, decision.decided_by_role) == ("u-underwriter", "UNDERWRITER")
    assert decision.comment == "Two documents failed verification"
    assert decision.id.startswith("DEC-")
    (entry,) = AuditService(db).query(action=AuditAction.APPLICATION_REJECTED)
    assert (entry.actor_id, entry.entity_id, entry.policy_version) == (
        "u-underwriter",
        application.id,
        1,
    )


def test_rejecting_from_docs_pending_clears_the_resume_state(
    db: Session, service: UnderwritingService
) -> None:
    application, _ = make_docs_pending(db, ApplicationState.MANUAL_REVIEW, [REJECTED])
    service.reject_application(application.id, "R-DOC-01", "Not re-uploaded", UNDERWRITER)
    assert (application.state, application.resume_state) == ("REJECTED", None)


@pytest.mark.parametrize("state", [s for s in ApplicationState if s not in REJECT_STATES])
def test_reject_application_is_refused_in_every_other_state(
    db: Session, service: UnderwritingService, state: ApplicationState
) -> None:
    application = make_application(db, state=state.value)
    with pytest.raises(InvalidStateTransitionError):
        service.reject_application(application.id, "R-DOC-01", "Failed", UNDERWRITER)
    assert application.state == state.value
    assert DecisionRepository(db).list_for_application(application.id) == []
    assert AuditService(db).count() == 0


def test_reason_code_must_exist_in_the_pinned_policy_not_the_active_one(
    db: Session, service: UnderwritingService
) -> None:
    add_old_policy_without_reason_code(db, 2, "R-DOC-01")
    pinned_old = make_application(db, state="MANUAL_REVIEW", policy_version=2)
    with pytest.raises(ValidationError):
        service.reject_application(pinned_old.id, "R-DOC-01", "Failed", UNDERWRITER)
    assert pinned_old.state == "MANUAL_REVIEW"
    assert DecisionRepository(db).list_for_application(pinned_old.id) == []
    pinned_active = make_application(db, state="MANUAL_REVIEW", policy_version=1)
    service.reject_application(pinned_active.id, "R-DOC-01", "Failed", UNDERWRITER)
    assert pinned_active.state == "REJECTED"


def test_audit_carries_the_pinned_policy_version(db: Session, service: UnderwritingService) -> None:
    add_old_policy_without_reason_code(db, 2, "R-SCR-02")
    application = make_application(db, state="MANUAL_REVIEW", policy_version=2)
    document = make_checklist(db, application, [UPLOADED])[0]
    service.verify(document.id, UNDERWRITER)
    service.reject_application(application.id, "R-DOC-01", "Failed", UNDERWRITER)
    versions = {e.policy_version for e in AuditService(db).query()}
    assert versions == {2}


@pytest.mark.parametrize("code", ["R-NOPE-01", "", "r-doc-01"])
def test_unknown_reason_code_is_a_validation_error(
    db: Session, service: UnderwritingService, code: str
) -> None:
    application = make_application(db, state="MANUAL_REVIEW")
    with pytest.raises(ValidationError):
        service.reject_application(application.id, code, "Failed", UNDERWRITER)
    assert application.state == "MANUAL_REVIEW"
    assert AuditService(db).count() == 0


@pytest.mark.parametrize("comment", ["", "   ", "x" * 1001])
def test_comment_must_be_1_to_1000_characters(
    db: Session, service: UnderwritingService, comment: str
) -> None:
    application = make_application(db, state="MANUAL_REVIEW")
    with pytest.raises(ValidationError):
        service.reject_application(application.id, "R-DOC-01", comment, UNDERWRITER)
    assert application.state == "MANUAL_REVIEW"


def test_reject_application_for_unknown_application(service: UnderwritingService) -> None:
    with pytest.raises(NotFoundError):
        service.reject_application("APP-999999", "R-DOC-01", "Failed", UNDERWRITER)
