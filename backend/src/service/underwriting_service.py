"""Underwriter actions on documents and applications (E6-S1 AC2, AC3, AC4, AC5).

Every action is audited with the underwriter id and the application's pinned policy version.
"""

from collections.abc import Collection

from sqlalchemy.orm import Session

from src.config.masking import redact_text
from src.repository.application_repository import ApplicationRepository
from src.repository.decision_repository import DecisionRepository
from src.repository.document_repository import DocumentRepository
from src.repository.ids import IdSequenceRepository
from src.repository.models.application import Application
from src.repository.models.decision import Decision
from src.repository.models.document import Document
from src.service.application_query_service import ApplicationQueryService
from src.service.application_state_service import ApplicationStateService
from src.service.audit_service import AuditService
from src.service.authorization import require_role
from src.service.clock_service import ClockService
from src.service.document_service import (
    get_application,
    get_document,
    list_documents,
)
from src.service.policy_service import PolicyService
from src.types.enums import ApplicationState, AuditAction, DecisionOutcome, DocumentStatus, Role
from src.types.errors import ForbiddenError, InvalidStateTransitionError, ValidationError
from src.types.identity import Actor
from src.types.pagination import Page
from src.types.policy_document import PolicyDocument
from src.types.state_machine import assert_transition
from src.types.views.application_views import ApplicationSummary

MAX_REASON_LENGTH = 500
MAX_COMMENT_LENGTH = 1000
MAX_REUPLOAD_COMMENT_LENGTH = 500
AUTO_VERIFY_STATES = frozenset(
    {ApplicationState.AUTO_APPROVED, ApplicationState.MANUAL_REVIEW, ApplicationState.OVERRIDDEN}
)
QUEUE_STATES = frozenset(
    {
        ApplicationState.MANUAL_REVIEW,
        ApplicationState.AUTO_APPROVED,
        ApplicationState.OVERRIDDEN,
        ApplicationState.DOCS_VERIFIED,
    }
)
_QUEUE_READERS = (Role.UNDERWRITER, Role.ADMIN)
_DOCUMENT = "document"
_APPLICATION = "application"
_DECISION_PREFIX = "DEC"


class UnderwritingService:
    def __init__(self, session: Session) -> None:
        self._session = session
        self._documents = DocumentRepository(session)
        self._applications = ApplicationRepository(session)
        self._decisions = DecisionRepository(session)
        self._policies = PolicyService(session)
        self._ids = IdSequenceRepository(session)
        self._states = ApplicationStateService(session)
        self._audit = AuditService(session)
        self._clock = ClockService(session)
        self._queries = ApplicationQueryService(session)

    def queue(
        self,
        actor: Actor,
        states: Collection[ApplicationState] | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> Page[ApplicationSummary]:
        """EP-21: applications awaiting underwriting, oldest submission first.

        `states` narrows the queue; empty or None means every queue state, and a state outside
        the queue states is a ValidationError.
        """
        if actor.role not in _QUEUE_READERS:
            raise ForbiddenError(required_roles=[role.value for role in _QUEUE_READERS])
        wanted = frozenset(states) if states else QUEUE_STATES
        if not wanted <= QUEUE_STATES:
            raise ValidationError(
                "Status is not an underwriting queue state",
                errors=[{"field": "status", "message": "Must be an underwriting queue state"}],
            )
        return self._queries.list_applications(
            actor, sorted(wanted), limit=limit, offset=offset, oldest_first=True
        )

    def verify(self, document_id: str, underwriter: Actor) -> Document:
        """UPLOADED -> VERIFIED; moves the application to DOCS_VERIFIED when all are."""
        require_role(underwriter, Role.UNDERWRITER)
        document, application = self._uploaded_document(document_id)
        self._review(document, DocumentStatus.VERIFIED, None, underwriter)
        self._audit_document(
            AuditAction.DOCUMENT_VERIFIED, document, application, underwriter, "Verified"
        )
        self._advance_when_all_verified(application, underwriter)
        return document

    def reject(self, document_id: str, reason: str, underwriter: Actor) -> Document:
        """UPLOADED -> REJECTED with a 1..500 character reason."""
        require_role(underwriter, Role.UNDERWRITER)
        text = reason.strip()
        if not 1 <= len(text) <= MAX_REASON_LENGTH:
            raise ValidationError("Reason must be 1 to 500 characters")
        text = redact_text(text)
        document, application = self._uploaded_document(document_id)
        self._review(document, DocumentStatus.REJECTED, text, underwriter)
        self._audit_document(
            AuditAction.DOCUMENT_REJECTED, document, application, underwriter, "Rejected", text
        )
        return document

    def request_reupload(
        self, application_id: str, underwriter: Actor, comment: str | None = None
    ) -> Application:
        """Move to DOCS_PENDING; allowed only while at least one document is REJECTED."""
        require_role(underwriter, Role.UNDERWRITER)
        note = comment.strip() if comment else ""
        if len(note) > MAX_REUPLOAD_COMMENT_LENGTH:
            raise ValidationError(
                "Comment must be at most 500 characters",
                errors=[{"field": "comment", "message": "Comment must be at most 500 characters"}],
            )
        note = redact_text(note)
        application = get_application(self._session, application_id)
        documents = list_documents(self._session, application.id)
        if not any(d.status == DocumentStatus.REJECTED for d in documents):
            raise InvalidStateTransitionError("No rejected document to re-upload")
        previous = application.state
        self._states.transition(application, ApplicationState.DOCS_PENDING, underwriter)
        summary = "Re-upload requested" + (f": {note}" if note else "")
        self._audit.record(
            underwriter.user_id,
            underwriter.role,
            AuditAction.REUPLOAD_REQUESTED,
            _APPLICATION,
            application.id,
            summary,
            application.policy_version,
            changes={"resume_state": previous},
        )
        return application

    def reject_application(
        self, application_id: str, reason_code: str, comment: str, underwriter: Actor
    ) -> Application:
        """Reject the application and record a REJECT decision under the pinned policy."""
        require_role(underwriter, Role.UNDERWRITER)
        application = get_application(self._session, application_id)
        assert_transition(ApplicationState(application.state), ApplicationState.REJECTED)
        text = comment.strip()
        if not 1 <= len(text) <= MAX_COMMENT_LENGTH:
            raise ValidationError("Comment must be 1 to 1000 characters")
        text = redact_text(text)
        self._require_pinned_reason_code(application, reason_code)
        self._states.transition(application, ApplicationState.REJECTED, underwriter)
        self._record_rejection(application, reason_code, text, underwriter)
        return application

    def _uploaded_document(self, document_id: str) -> tuple[Document, Application]:
        document = get_document(self._session, document_id)
        if document.status != DocumentStatus.UPLOADED:
            raise InvalidStateTransitionError(
                f"Only UPLOADED documents can be reviewed, not {document.status}"
            )
        return document, get_application(self._session, document.application_id)

    def _review(
        self, document: Document, status: DocumentStatus, reason: str | None, underwriter: Actor
    ) -> None:
        self._documents.update_status(document.id, status, reason)
        document.reviewed_by = underwriter.user_id
        document.reviewed_at = self._clock.now_utc()

    def _audit_document(
        self,
        action: AuditAction,
        document: Document,
        application: Application,
        underwriter: Actor,
        verb: str,
        reason: str | None = None,
    ) -> None:
        changes: dict[str, str] = {
            "application_id": application.id,
            "status": document.status,
        }
        if reason is not None:
            changes["reason"] = reason
        self._audit.record(
            underwriter.user_id,
            underwriter.role,
            action,
            _DOCUMENT,
            document.id,
            f"{verb} {document.document_type}",
            application.policy_version,
            changes=changes,
        )

    def _advance_when_all_verified(self, application: Application, underwriter: Actor) -> None:
        if ApplicationState(application.state) not in AUTO_VERIFY_STATES:
            return
        documents = list_documents(self._session, application.id)
        if all(d.status == DocumentStatus.VERIFIED for d in documents):
            self._states.transition(application, ApplicationState.DOCS_VERIFIED, underwriter)

    def _require_pinned_reason_code(self, application: Application, reason_code: str) -> None:
        detail = self._policies.get_version(application.policy_version)
        policy = PolicyDocument.model_validate(detail.model_dump()["document"])
        if reason_code not in {r.code for r in policy.reason_codes}:
            raise ValidationError(
                f"Reason code {reason_code} is not in policy version {application.policy_version}"
            )

    def _record_rejection(
        self, application: Application, reason_code: str, comment: str, underwriter: Actor
    ) -> None:
        self._decisions.add(
            Decision(
                id=self._ids.next_id(_DECISION_PREFIX),
                application_id=application.id,
                outcome=DecisionOutcome.REJECT.value,
                reason_codes=[reason_code],
                policy_version=application.policy_version,
                decided_by=underwriter.user_id,
                decided_by_role=underwriter.role.value,
                comment=comment,
                decided_at=self._clock.now_utc(),
                business_date=self._clock.today(),
            )
        )
        self._audit.record(
            underwriter.user_id,
            underwriter.role,
            AuditAction.APPLICATION_REJECTED,
            _APPLICATION,
            application.id,
            f"Application rejected: {reason_code}",
            application.policy_version,
            changes={"reason_code": reason_code, "comment": comment},
        )
