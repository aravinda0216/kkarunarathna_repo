"""E6-S1 AC2-AC3 (F122-F127): document review and automatic DOCS_VERIFIED.

AC4-AC5 live in test_underwriting_application_actions.py.
"""

import pytest
from sqlalchemy.orm import Session

from src.repository.application_repository import ApplicationRepository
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
    make_checklist,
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
