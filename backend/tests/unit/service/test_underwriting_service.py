"""E6-S1 AC2-AC5 (F122-F127): document review, re-upload request and application rejection."""

import pytest
from sqlalchemy.orm import Session

from src.repository.application_repository import ApplicationRepository
from src.repository.decision_repository import DecisionRepository
from src.service.audit_service import AuditService
from src.service.underwriting_service import UnderwritingService
from src.types.enums import ApplicationState, AuditAction, DocumentStatus, Role
from src.types.errors import (
    ForbiddenError,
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


# ---- AC2: verify / reject -------------------------------------------------------------


def test_verify_marks_verified_and_audits_actor_and_policy_version(
    db: Session, service: UnderwritingService
) -> None:
    application = make_application(db, state="MANUAL_REVIEW")
    first = make_checklist(db, application, [UPLOADED, UPLOADED])[0]
    result = service.verify(first.id, UNDERWRITER)
    assert result.status == "VERIFIED"
    assert result.reviewed_by == UNDERWRITER.user_id
    assert result.reviewed_at is not None
    assert result.filename == "ID_PROOF.pdf"
    assert result.size_bytes == 2048
    (entry,) = AuditService(db).query(action=AuditAction.DOCUMENT_VERIFIED)
    assert (entry.actor_id, entry.actor_role, entry.entity_id) == (
        "u-underwriter",
        Role.UNDERWRITER,
        first.id,
    )
    assert entry.policy_version == application.policy_version
    assert entry.changes == {"application_id": application.id, "status": "VERIFIED"}


def test_reject_records_the_trimmed_reason_and_audits(
    db: Session, service: UnderwritingService
) -> None:
    application = make_application(db, state="MANUAL_REVIEW")
    document = make_checklist(db, application, [UPLOADED, UPLOADED])[0]
    result = service.reject(document.id, "  Address proof is blurred  ", UNDERWRITER)
    assert (result.status, result.rejection_reason) == ("REJECTED", "Address proof is blurred")
    assert application.state == "MANUAL_REVIEW"
    (entry,) = AuditService(db).query(action=AuditAction.DOCUMENT_REJECTED)
    assert entry.actor_id == "u-underwriter"
    assert entry.policy_version == 1
    assert entry.changes is not None
    assert entry.changes["reason"] == "Address proof is blurred"


@pytest.mark.parametrize("reason", ["", "   ", "x" * 501])
def test_reject_requires_a_reason_of_1_to_500_characters(
    db: Session, service: UnderwritingService, reason: str
) -> None:
    application = make_application(db, state="MANUAL_REVIEW")
    document = make_checklist(db, application, [UPLOADED])[0]
    with pytest.raises(ValidationError):
        service.reject(document.id, reason, UNDERWRITER)
    assert (document.status, AuditService(db).count()) == ("UPLOADED", 0)


def test_reject_accepts_the_maximum_length_reason(
    db: Session, service: UnderwritingService
) -> None:
    application = make_application(db, state="MANUAL_REVIEW")
    document = make_checklist(db, application, [UPLOADED])[0]
    assert service.reject(document.id, "x" * 500, UNDERWRITER).rejection_reason == "x" * 500


@pytest.mark.parametrize("status", [s for s in DocumentStatus if s is not DocumentStatus.UPLOADED])
def test_only_uploaded_documents_can_be_marked(
    db: Session, service: UnderwritingService, status: DocumentStatus
) -> None:
    application = make_application(db, state="MANUAL_REVIEW")
    document = make_checklist(db, application, [status])[0]
    with pytest.raises(InvalidStateTransitionError):
        service.verify(document.id, UNDERWRITER)
    with pytest.raises(InvalidStateTransitionError):
        service.reject(document.id, "Blurred", UNDERWRITER)
    assert document.status == status.value
    assert AuditService(db).count() == 0


def test_unknown_document_is_not_found(service: UnderwritingService) -> None:
    with pytest.raises(NotFoundError):
        service.verify("DOC-999999", UNDERWRITER)
    with pytest.raises(NotFoundError):
        service.reject("DOC-999999", "Blurred", UNDERWRITER)


@pytest.mark.parametrize("role", NOT_UNDERWRITERS)
def test_only_underwriters_act(db: Session, service: UnderwritingService, role: Role) -> None:
    application = make_application(db, state="MANUAL_REVIEW")
    document = make_checklist(db, application, [UPLOADED])[0]
    actor = _as(role)
    with pytest.raises(ForbiddenError):
        service.verify(document.id, actor)
    with pytest.raises(ForbiddenError):
        service.reject(document.id, "Blurred", actor)
    with pytest.raises(ForbiddenError):
        service.request_reupload(application.id, actor)
    with pytest.raises(ForbiddenError):
        service.reject_application(application.id, "R-DOC-01", "Failed", actor)
    assert (document.status, application.state) == ("UPLOADED", "MANUAL_REVIEW")


# ---- AC3: automatic DOCS_VERIFIED ------------------------------------------------------


@pytest.mark.parametrize("state", REVIEW_STATES)
def test_last_verification_moves_the_application_to_docs_verified(
    db: Session, service: UnderwritingService, state: str
) -> None:
    application = make_application(db, state=state)
    documents = make_checklist(db, application, [VERIFIED, UPLOADED, UPLOADED])
    service.verify(documents[1].id, UNDERWRITER)
    assert application.state == state
    service.verify(documents[2].id, UNDERWRITER)
    assert application.state == "DOCS_VERIFIED"
    history = ApplicationRepository(db).list_history(application.id)
    assert (history[-1].from_state, history[-1].to_state) == (state, "DOCS_VERIFIED")
    assert history[-1].actor_id == UNDERWRITER.user_id


def test_rejecting_a_document_never_advances_the_application(
    db: Session, service: UnderwritingService
) -> None:
    application = make_application(db, state="AUTO_APPROVED")
    documents = make_checklist(db, application, [VERIFIED, UPLOADED])
    service.reject(documents[1].id, "Blurred", UNDERWRITER)
    assert application.state == "AUTO_APPROVED"


def test_pending_document_blocks_advancing(db: Session, service: UnderwritingService) -> None:
    application = make_application(db, state="AUTO_APPROVED")
    documents = make_checklist(db, application, [UPLOADED, PENDING])
    service.verify(documents[0].id, UNDERWRITER)
    assert application.state == "AUTO_APPROVED"


@pytest.mark.parametrize("state", [ApplicationState.DOCS_PENDING, ApplicationState.DOCS_VERIFIED])
def test_verifying_outside_the_three_review_states_does_not_advance(
    db: Session, service: UnderwritingService, state: ApplicationState
) -> None:
    application = make_application(db, state=state.value)
    document = make_checklist(db, application, [UPLOADED])[0]
    service.verify(document.id, UNDERWRITER)
    assert application.state == state.value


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
