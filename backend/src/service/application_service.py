"""Application intake (E5-S4): policy lookup, income check, scoring, decision and checklist.

Every input to the outcome is the command, the pinned policy document and the business date
(SM-05). The income check runs before anything is persisted (AC-05).
"""

import hashlib
from datetime import date
from typing import NamedTuple

from sqlalchemy.orm import Session

from src.config.masking import mask_aadhaar, mask_pan
from src.repository.adapters.bureau_stub import BureauStub
from src.repository.application_repository import ApplicationRepository
from src.repository.decision_repository import DecisionRepository
from src.repository.document_repository import DocumentRepository
from src.repository.ids import IdSequenceRepository
from src.repository.models.application import (
    Application,
    ApplicationStateHistory,
    BureauReport,
    CreditScore,
)
from src.repository.models.decision import Decision
from src.repository.policy_version_repository import PolicyVersionRepository
from src.repository.scoring_repository import ScoringRepository
from src.service import rules_engine
from src.service.application_query_service import ApplicationQueryService
from src.service.application_state_service import ApplicationStateService
from src.service.audit_service import AuditService
from src.service.clock_service import ClockService
from src.service.scoring_service import ScoringService
from src.types.enums import ApplicationState, AuditAction, DecisionOutcome
from src.types.errors import PolicyViolationError, ValidationError
from src.types.identity import Actor
from src.types.policy_document import PolicyDocument, Product
from src.types.underwriting import BureauFlags, DecisionResult, ScoreResult
from src.types.views.application_views import ApplicationDetail, SubmitApplicationCommand

_APPLICATION_PREFIX = "APP"
_HISTORY_PREFIX = "ASH"
_DECISION_PREFIX = "DEC"
_BUREAU_PREFIX = "BUR"
_SCORE_PREFIX = "SCO"
_ENTITY = "application"
_SYSTEM = "SYSTEM"
_OUTCOME_STATES = {
    DecisionOutcome.AUTO_APPROVE: ApplicationState.AUTO_APPROVED,
    DecisionOutcome.AUTO_REJECT: ApplicationState.AUTO_REJECTED,
    DecisionOutcome.MANUAL_REVIEW: ApplicationState.MANUAL_REVIEW,
}


class _Identity(NamedTuple):
    pan_masked: str
    aadhaar_masked: str
    pan_sha256: str
    pan: str

    def __repr__(self) -> str:
        return f"_Identity(pan_masked={self.pan_masked!r}, aadhaar_masked={self.aadhaar_masked!r})"


def _age_on(born: date, today: date) -> int:
    had_birthday = (today.month, today.day) >= (born.month, born.day)
    return today.year - born.year - (0 if had_birthday else 1)


def _identity(command: SubmitApplicationCommand) -> _Identity:
    """Masked identifiers and the PAN hash; malformed values never echo the input."""
    pan = command.pan.get_secret_value().strip().upper()
    try:
        pan_masked = mask_pan(pan)
        aadhaar_masked = mask_aadhaar(command.aadhaar.get_secret_value())
    except ValueError as error:
        raise ValidationError(
            "PAN or Aadhaar is malformed",
            errors=[{"product_code": None, "field": "identity", "message": str(error)}],
        ) from error
    return _Identity(pan_masked, aadhaar_masked, hashlib.sha256(pan.encode()).hexdigest(), pan)


class ApplicationService:
    def __init__(self, session: Session, bureau: BureauStub | None = None) -> None:
        self._policies = PolicyVersionRepository(session)
        self._applications = ApplicationRepository(session)
        self._decisions = DecisionRepository(session)
        self._documents = DocumentRepository(session)
        self._scoring_rows = ScoringRepository(session)
        self._ids = IdSequenceRepository(session)
        self._states = ApplicationStateService(session)
        self._audit = AuditService(session)
        self._clock = ClockService(session)
        self._scoring = ScoringService()
        self._bureau = bureau if bureau is not None else BureauStub()
        self._queries = ApplicationQueryService(session)

    def submit(self, actor: Actor, command: SubmitApplicationCommand) -> ApplicationDetail:
        """Create the application pinned to the active policy version and decide it.

        Raises ValidationError for an unknown product or malformed identifiers and
        PolicyViolationError(['R-INC-01']) for income below the minimum; both before any write.
        """
        active = self._policies.get_active()
        product = self._product(
            PolicyDocument.model_validate(active.document).products, command.product_code
        )
        identity = _identity(command)
        self._require_minimum_income(product, command)
        today = self._clock.today()
        age = _age_on(command.date_of_birth, today)
        flags = self._bureau.lookup(identity.pan)
        score = self._scoring.score(age, command.declared_monthly_income, flags)
        result = rules_engine.decide(
            product,
            rules_engine.hard_rules(product, age, command.amount, command.tenure_months),
            score.score,
        )
        application = self._create(actor, command, product, active.version, identity, age)
        self._record_outcome(actor, application, flags, score, result)
        self._documents.create_checklist(
            application.id, rules_engine.checklist(product), self._clock.now_utc()
        )
        self._audit_submission(actor, application, result)
        return self._queries.get(application.id, actor)

    @staticmethod
    def _product(products: list[Product], code: str) -> Product:
        for product in products:
            if product.code == code:
                return product
        raise ValidationError(
            "Unknown product",
            errors=[{"product_code": None, "field": "product_code", "message": "Unknown product"}],
        )

    @staticmethod
    def _require_minimum_income(product: Product, command: SubmitApplicationCommand) -> None:
        violations = rules_engine.check_income(product, command.declared_monthly_income)
        if violations:
            raise PolicyViolationError(violations)

    def _create(
        self,
        actor: Actor,
        command: SubmitApplicationCommand,
        product: Product,
        policy_version: int,
        identity: _Identity,
        age: int,
    ) -> Application:
        now = self._clock.now_utc()
        today = self._clock.today()
        application = self._applications.add(
            Application(
                id=self._ids.next_id(_APPLICATION_PREFIX),
                applicant_id=actor.user_id,
                product_code=product.code,
                product_name=product.name,
                policy_version=policy_version,
                amount=command.amount,
                tenure_months=command.tenure_months,
                declared_monthly_income=command.declared_monthly_income,
                date_of_birth=command.date_of_birth,
                age_at_submission=age,
                pan_masked=identity.pan_masked,
                aadhaar_masked=identity.aadhaar_masked,
                pan_sha256=identity.pan_sha256,
                state=ApplicationState.SUBMITTED.value,
                resume_state=None,
                submitted_business_date=today,
                created_at=now,
                updated_at=now,
            )
        )
        self._applications.add_history(
            ApplicationStateHistory(
                id=self._ids.next_id(_HISTORY_PREFIX),
                application_id=application.id,
                from_state=None,
                to_state=ApplicationState.SUBMITTED.value,
                actor_id=actor.user_id,
                business_date=today,
                changed_at=now,
            )
        )
        return application

    def _record_outcome(
        self,
        actor: Actor,
        application: Application,
        flags: BureauFlags,
        score: ScoreResult,
        result: DecisionResult,
    ) -> None:
        now = self._clock.now_utc()
        self._states.transition(application, ApplicationState.SCORED, actor)
        self._scoring_rows.add_bureau_report(
            BureauReport(
                id=self._ids.next_id(_BUREAU_PREFIX),
                application_id=application.id,
                created_at=now,
                **flags.model_dump(),
            )
        )
        self._scoring_rows.add_credit_score(
            CreditScore(
                id=self._ids.next_id(_SCORE_PREFIX),
                application_id=application.id,
                score=score.score,
                inputs=score.inputs,
                created_at=now,
            )
        )
        self._states.transition(application, _OUTCOME_STATES[result.outcome], actor)
        self._decisions.add(
            Decision(
                id=self._ids.next_id(_DECISION_PREFIX),
                application_id=application.id,
                outcome=result.outcome.value,
                reason_codes=result.reason_codes,
                policy_version=application.policy_version,
                decided_by=_SYSTEM,
                decided_by_role=None,
                comment=None,
                decided_at=now,
                business_date=self._clock.today(),
            )
        )

    def _audit_submission(
        self, actor: Actor, application: Application, result: DecisionResult
    ) -> None:
        self._audit.record(
            actor.user_id,
            actor.role,
            AuditAction.APPLICATION_SUBMITTED,
            _ENTITY,
            application.id,
            f"Application {application.id} submitted for {application.product_code}: "
            f"{result.outcome.value}",
            application.policy_version,
            changes={
                "product_code": application.product_code,
                "outcome": result.outcome.value,
                "reason_codes": result.reason_codes,
            },
        )
