"""Admin oversight (E10-S1): filter applications and override AUTO_REJECT decisions.

Services never commit: the caller owns the transaction.
"""

from collections.abc import Collection

from sqlalchemy.orm import Session

from src.config.masking import redact_text
from src.repository.application_repository import ApplicationRepository
from src.repository.decision_repository import DecisionRepository
from src.repository.ids import IdSequenceRepository
from src.repository.models.application import Application, Override
from src.repository.models.decision import Decision
from src.repository.override_repository import OverrideRepository
from src.service.application_query_service import ApplicationQueryService
from src.service.application_state_service import ApplicationStateService
from src.service.audit_service import AuditService
from src.service.authorization import require_role
from src.service.clock_service import ClockService
from src.service.policy_service import PolicyService
from src.types.enums import ApplicationState, AuditAction, DecisionOutcome, Role
from src.types.errors import InvalidStateTransitionError, NotFoundError, ValidationError
from src.types.identity import Actor
from src.types.pagination import Page, PageParams
from src.types.policy_document import PolicyDocument
from src.types.views.application_views import ApplicationSummary, OverrideResult, OverrideView

MIN_COMMENT_LENGTH = 10
MAX_COMMENT_LENGTH = 1000
_OVERRIDE_PREFIX = "OVR"
_DECISION_PREFIX = "DEC"
_ENTITY = "application"
_COMMENT_MESSAGE = f"Comment must be {MIN_COMMENT_LENGTH} to {MAX_COMMENT_LENGTH} characters"
_REASON_MESSAGE = "Reason code is not defined in the application's pinned policy"


class AdminService:
    def __init__(self, session: Session) -> None:
        self._applications = ApplicationRepository(session)
        self._decisions = DecisionRepository(session)
        self._overrides = OverrideRepository(session)
        self._queries = ApplicationQueryService(session)
        self._ids = IdSequenceRepository(session)
        self._states = ApplicationStateService(session)
        self._policies = PolicyService(session)
        self._audit = AuditService(session)
        self._clock = ClockService(session)

    def list_applications(
        self,
        admin: Actor,
        states: Collection[ApplicationState] | None = None,
        product_code: str | None = None,
        page: PageParams | None = None,
    ) -> Page[ApplicationSummary]:
        """Applications matching every filter given, newest first (EP-32 ApplicationSummary).

        Raises ForbiddenError unless `admin` holds the ADMIN role.
        """
        require_role(admin, Role.ADMIN)
        params = page or PageParams()
        return self._queries.list_applications(
            admin, states, product_code, limit=params.limit, offset=params.offset
        )

    def override(
        self, application_id: str, reason_code: str, comment: str, admin: Actor
    ) -> OverrideResult:
        """Send an AUTO_REJECTED application to document verification (OVERRIDDEN).

        Checks run in this order, all before any write: caller is ADMIN (ForbiddenError),
        application exists (NotFoundError),
        state is AUTO_REJECTED (InvalidStateTransitionError), comment length, then reason
        code in the pinned policy (both ValidationError).
        """
        require_role(admin, Role.ADMIN)
        app = self._applications.get(application_id)
        if app is None:
            raise NotFoundError(f"Application {application_id} not found")
        original = self._original_rejection(app)
        trimmed = comment.strip()
        self._validate(app, reason_code, trimmed)
        trimmed = redact_text(trimmed)
        self._states.transition(app, ApplicationState.OVERRIDDEN, admin)
        override = self._store_override(app, original, reason_code, trimmed, admin)
        self._audit_override(override, admin)
        return OverrideResult(
            id=app.id,
            state=ApplicationState(app.state),
            override=OverrideView.model_validate(override, from_attributes=True),
        )

    def _original_rejection(self, app: Application) -> Decision:
        rejections = [
            decision
            for decision in self._decisions.list_for_application(app.id)
            if decision.outcome == DecisionOutcome.AUTO_REJECT
        ]
        if app.state != ApplicationState.AUTO_REJECTED or not rejections:
            raise InvalidStateTransitionError(
                f"Only AUTO_REJECTED applications can be overridden; {app.id} is {app.state}"
            )
        return rejections[-1]

    def _validate(self, app: Application, reason_code: str, comment: str) -> None:
        errors: list[dict[str, str]] = []
        if not MIN_COMMENT_LENGTH <= len(comment) <= MAX_COMMENT_LENGTH:
            errors.append({"field": "comment", "message": _COMMENT_MESSAGE})
        detail = self._policies.get_version(app.policy_version).model_dump()
        pinned = PolicyDocument.model_validate(detail["document"])
        if reason_code not in {reason.code for reason in pinned.reason_codes}:
            errors.append({"field": "reason_code", "message": _REASON_MESSAGE})
        if errors:
            raise ValidationError("Override is invalid", errors=errors)

    def _store_override(
        self, app: Application, original: Decision, reason_code: str, comment: str, admin: Actor
    ) -> Override:
        now = self._clock.now_utc()
        today = self._clock.today()
        self._decisions.add(
            Decision(
                id=self._ids.next_id(_DECISION_PREFIX),
                application_id=app.id,
                outcome=DecisionOutcome.OVERRIDE.value,
                reason_codes=[reason_code],
                policy_version=app.policy_version,
                decided_by=admin.user_id,
                decided_by_role=admin.role.value,
                comment=comment,
                decided_at=now,
                business_date=today,
            )
        )
        return self._overrides.add(
            Override(
                id=self._ids.next_id(_OVERRIDE_PREFIX),
                application_id=app.id,
                admin_id=admin.user_id,
                original_outcome=DecisionOutcome.AUTO_REJECT.value,
                original_decision_id=original.id,
                reason_code=reason_code,
                comment=comment,
                policy_version=app.policy_version,
                created_at=now,
                business_date=today,
            )
        )

    def _audit_override(self, override: Override, admin: Actor) -> None:
        self._audit.record(
            admin.user_id,
            admin.role,
            AuditAction.DECISION_OVERRIDDEN,
            _ENTITY,
            override.application_id,
            f"AUTO_REJECT overridden with reason {override.reason_code}",
            override.policy_version,
            changes={
                "before": {"state": ApplicationState.AUTO_REJECTED.value},
                "after": {"state": ApplicationState.OVERRIDDEN.value},
                "original_decision": DecisionOutcome.AUTO_REJECT.value,
                "original_decision_id": override.original_decision_id,
                "reason_code": override.reason_code,
                "policy_version": override.policy_version,
            },
        )
