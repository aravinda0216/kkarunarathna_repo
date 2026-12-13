"""Application read side (EP-16, EP-17): ownership, role-based redaction and pinned reason codes."""

from collections import Counter
from collections.abc import Collection

from sqlalchemy import select
from sqlalchemy.orm import Session

from src.repository.application_repository import ApplicationRepository
from src.repository.decision_repository import DecisionRepository
from src.repository.loan_repository import LoanRepository
from src.repository.models.application import Application
from src.repository.models.decision import Decision
from src.repository.models.document import Document
from src.repository.override_repository import OverrideRepository
from src.repository.policy_version_repository import PolicyVersionRepository
from src.repository.scoring_repository import ScoringRepository
from src.repository.user_repository import UserRepository
from src.types.enums import ApplicationState, DecisionOutcome, DocumentStatus, Role
from src.types.errors import ForbiddenError, NotFoundError
from src.types.identity import Actor
from src.types.money import Rate
from src.types.pagination import Page
from src.types.policy_document import PolicyDocument
from src.types.underwriting import BureauFlags
from src.types.views.application_views import (
    ApplicationDetail,
    ApplicationSummary,
    DecisionView,
    DocumentCounts,
    DocumentView,
    OverrideView,
    ReasonCodeView,
    TimelineEntry,
)

_STAFF = frozenset({Role.UNDERWRITER, Role.ADMIN})
_READERS = _STAFF | {Role.APPLICANT}
_NO_DESCRIPTION = "Reason code is not described in the pinned policy"


class ApplicationQueryService:
    def __init__(self, session: Session) -> None:
        self._session = session
        self._applications = ApplicationRepository(session)
        self._decisions = DecisionRepository(session)
        self._loans = LoanRepository(session)
        self._overrides = OverrideRepository(session)
        self._scores = ScoringRepository(session)
        self._users = UserRepository(session)
        self._policies = PolicyVersionRepository(session)

    def get(self, application_id: str, actor: Actor) -> ApplicationDetail:
        """One application. Another applicant's application is NotFoundError, not Forbidden."""
        self._require_reader(actor)
        application = self._applications.get(application_id)
        if application is None or not self._may_see(actor, application):
            raise NotFoundError("Application not found")
        return self._detail(application, actor)

    def list_applications(
        self,
        actor: Actor,
        states: Collection[ApplicationState] | None = None,
        product_code: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> Page[ApplicationSummary]:
        """Applications newest first; an applicant sees only their own."""
        self._require_reader(actor)
        owner = actor.user_id if actor.role is Role.APPLICANT else None
        rows = self._applications.list(owner, states, product_code)
        names = self._users.display_names({row.applicant_id for row in rows})
        window = rows[offset : offset + limit]
        return Page[ApplicationSummary](
            items=[
                self._summary(
                    row,
                    actor,
                    names[row.applicant_id],
                    self._decisions.list_for_application(row.id),
                )
                for row in window
            ],
            total=len(rows),
            limit=limit,
            offset=offset,
        )

    @staticmethod
    def _require_reader(actor: Actor) -> None:
        if actor.role not in _READERS:
            raise ForbiddenError(required_roles=sorted(_READERS))

    @staticmethod
    def _may_see(actor: Actor, application: Application) -> bool:
        return actor.role in _STAFF or application.applicant_id == actor.user_id

    def _summary(
        self, application: Application, actor: Actor, name: str, decisions: list[Decision]
    ) -> ApplicationSummary:
        credit = self._scores.get_credit_score(application.id)
        return ApplicationSummary(
            id=application.id,
            applicant_id=application.applicant_id,
            applicant_name=name,
            product_code=application.product_code,
            product_name=application.product_name,
            amount=application.amount,
            tenure_months=application.tenure_months,
            state=ApplicationState(application.state),
            policy_version=application.policy_version,
            latest_outcome=DecisionOutcome(decisions[-1].outcome),
            score=credit.score if credit is not None and actor.role in _STAFF else None,
            document_counts=self._counts(self._documents(application.id)),
            submitted_at=application.created_at,
            updated_at=application.updated_at,
        )

    def _detail(self, application: Application, actor: Actor) -> ApplicationDetail:
        staff = actor.role in _STAFF
        names = self._users.display_names({application.applicant_id})
        decisions = self._decisions.list_for_application(application.id)
        views = [self._decision_view(decision, staff) for decision in decisions]
        summary = self._summary(application, actor, names[application.applicant_id], decisions)
        return ApplicationDetail(
            **dict(summary),
            annual_rate=_rate(self._document(application.policy_version), application.product_code),
            declared_monthly_income=application.declared_monthly_income,
            date_of_birth=application.date_of_birth,
            pan_masked=application.pan_masked,
            aadhaar_masked=application.aadhaar_masked,
            submitted_business_date=application.submitted_business_date,
            bureau_flags=self._bureau_flags(application.id) if staff else None,
            decision=views[-1],
            decisions=views,
            documents=[
                DocumentView.model_validate(document)
                for document in self._documents(application.id)
            ],
            timeline=[
                TimelineEntry.model_validate(entry)
                for entry in self._applications.list_history(application.id)
            ],
            loan_id=self._loan_id(application.id),
            override=self._override(application.id, staff),
        )

    def _document(self, version: int) -> PolicyDocument:
        row = self._policies.get(version)
        if row is None:
            raise NotFoundError(f"Policy version {version} not found")
        return PolicyDocument.model_validate(row.document)

    def _documents(self, application_id: str) -> list[Document]:
        return list(
            self._session.scalars(
                select(Document)
                .where(Document.application_id == application_id)
                .order_by(Document.position)
            )
        )

    @staticmethod
    def _counts(documents: list[Document]) -> DocumentCounts:
        by_status = Counter(document.status for document in documents)
        return DocumentCounts(
            pending=by_status[DocumentStatus.PENDING.value],
            uploaded=by_status[DocumentStatus.UPLOADED.value],
            verified=by_status[DocumentStatus.VERIFIED.value],
            rejected=by_status[DocumentStatus.REJECTED.value],
            total=len(documents),
        )

    def _decision_view(self, decision: Decision, staff: bool) -> DecisionView:
        pinned = self._document(decision.policy_version)
        described = {code.code: code for code in pinned.reason_codes}
        reasons = [
            ReasonCodeView(
                code=code,
                customer_message=described[code].customer_message
                if code in described
                else _NO_DESCRIPTION,
                internal_description=(
                    described[code].internal_description if staff and code in described else None
                ),
            )
            for code in decision.reason_codes
        ]
        return DecisionView(
            id=decision.id,
            outcome=DecisionOutcome(decision.outcome),
            reason_codes=reasons,
            customer_messages=[reason.customer_message for reason in reasons],
            policy_version=decision.policy_version,
            decided_by=decision.decided_by,
            decided_by_role=None
            if decision.decided_by_role is None
            else Role(decision.decided_by_role),
            comment=decision.comment,
            decided_at=decision.decided_at,
            business_date=decision.business_date,
        )

    def _bureau_flags(self, application_id: str) -> BureauFlags | None:
        report = self._scores.get_bureau_report(application_id)
        if report is None:
            return None
        return BureauFlags(
            prior_default=report.prior_default,
            recent_delinquency=report.recent_delinquency,
            high_existing_emi=report.high_existing_emi,
        )

    def _loan_id(self, application_id: str) -> str | None:
        return next(
            (loan.id for loan in self._loans.list() if loan.application_id == application_id),
            None,
        )

    def _override(self, application_id: str, staff: bool) -> OverrideView | None:
        override = self._overrides.get_for_application(application_id) if staff else None
        return None if override is None else OverrideView.model_validate(override)


def _rate(document: PolicyDocument, product_code: str) -> Rate:
    return next(
        product.annual_rate for product in document.products if product.code == product_code
    )
