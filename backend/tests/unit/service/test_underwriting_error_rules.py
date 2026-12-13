"""EP-22/EP-23 error rules for the underwriting service (E6-S1 AC4, AC5)."""

import pytest
from sqlalchemy.orm import Session

from src.service.audit_service import AuditService
from src.service.underwriting_service import UnderwritingService
from src.types.enums import ApplicationState, DocumentStatus
from src.types.errors import InvalidStateTransitionError, ValidationError
from tests.factories.applications import make_application
from tests.factories.documents import UNDERWRITER, make_checklist, seed_world

REJECTED = DocumentStatus.REJECTED
REJECT_STATES = {
    ApplicationState.MANUAL_REVIEW,
    ApplicationState.AUTO_APPROVED,
    ApplicationState.OVERRIDDEN,
    ApplicationState.DOCS_PENDING,
    ApplicationState.DOCS_VERIFIED,
}
DISALLOWED_STATES = [state for state in ApplicationState if state not in REJECT_STATES]


@pytest.fixture
def db(session: Session) -> Session:
    seed_world(session)
    return session


@pytest.fixture
def service(db: Session) -> UnderwritingService:
    return UnderwritingService(db)


def test_request_reupload_comment_is_at_most_500_characters(
    db: Session, service: UnderwritingService
) -> None:
    """EP-22: the optional comment is up to 500 characters; nothing changes when longer."""
    application = make_application(db, state="AUTO_APPROVED")
    make_checklist(db, application, [REJECTED])
    with pytest.raises(ValidationError):
        service.request_reupload(application.id, UNDERWRITER, "x" * 501)
    assert (application.state, application.resume_state) == ("AUTO_APPROVED", None)
    assert AuditService(db).count() == 0
    service.request_reupload(application.id, UNDERWRITER, "x" * 500)
    assert application.state == "DOCS_PENDING"


@pytest.mark.parametrize("state", DISALLOWED_STATES)
def test_disallowed_state_is_reported_before_reason_code_and_comment_errors(
    db: Session, service: UnderwritingService, state: ApplicationState
) -> None:
    """EP-23: 409 for a disallowed state even when the reason code and comment are invalid too."""
    application = make_application(db, state=state.value)
    with pytest.raises(InvalidStateTransitionError):
        service.reject_application(application.id, "NOT-A-CODE", "   ", UNDERWRITER)
    assert application.state == state.value
