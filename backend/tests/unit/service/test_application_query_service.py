"""E5-S4 ApplicationQueryService: EP-16 list and EP-17 detail read models."""

import pytest
from sqlalchemy.orm import Session

from src.repository.decision_repository import DecisionRepository
from src.repository.models.application import Override
from src.repository.policy_version_repository import PolicyVersionRepository
from src.service.application_query_service import ApplicationQueryService
from src.service.application_service import ApplicationService
from src.types.enums import ApplicationState, DecisionOutcome, DocumentStatus
from src.types.errors import ForbiddenError, NotFoundError
from src.types.views.application_views import ApplicationDetail
from tests.factories.applications import NOW, TODAY, make_application, make_decision, next_id
from tests.factories.intake import (
    ADMIN,
    APPLICANT,
    OPERATIONS,
    OTHER_APPLICANT,
    POLICY_MANAGER,
    UNDERWRITER,
    command,
    seed_intake,
)
from tests.factories.loans import make_loan


@pytest.fixture
def queries(session: Session) -> ApplicationQueryService:
    seed_intake(session)
    return ApplicationQueryService(session)


@pytest.fixture
def submitted(session: Session, queries: ApplicationQueryService) -> ApplicationDetail:
    return ApplicationService(session).submit(APPLICANT, command(pan="TRLPA0004K"))


def test_applicant_sees_own_application_without_staff_only_fields(
    queries: ApplicationQueryService, submitted: ApplicationDetail
) -> None:
    detail = queries.get(submitted.id, APPLICANT)
    assert (detail.score, detail.bureau_flags, detail.override) == (None, None, None)
    assert all(r.internal_description is None for r in detail.decision.reason_codes)
    assert detail.decision.customer_messages == [
        r.customer_message for r in detail.decision.reason_codes
    ]
    assert detail.decisions == [detail.decision]
    assert detail.document_counts.total == len(detail.documents) == 4
    assert detail.document_counts.pending == 4


@pytest.mark.parametrize("staff", [UNDERWRITER, ADMIN])
def test_staff_see_score_flags_and_internal_descriptions(
    queries: ApplicationQueryService, submitted: ApplicationDetail, staff: object
) -> None:
    detail = queries.get(submitted.id, staff)  # type: ignore[arg-type]
    assert detail.score == 690
    assert detail.bureau_flags is not None
    assert detail.bureau_flags.recent_delinquency is True
    assert all(r.internal_description for r in detail.decision.reason_codes)


def test_another_applicants_application_is_not_found(
    queries: ApplicationQueryService, submitted: ApplicationDetail
) -> None:
    with pytest.raises(NotFoundError):
        queries.get(submitted.id, OTHER_APPLICANT)


def test_unknown_application_is_not_found(queries: ApplicationQueryService) -> None:
    with pytest.raises(NotFoundError):
        queries.get("APP-999999", ADMIN)


@pytest.mark.parametrize("actor", [POLICY_MANAGER, OPERATIONS])
def test_non_reader_roles_are_forbidden(
    queries: ApplicationQueryService, submitted: ApplicationDetail, actor: object
) -> None:
    with pytest.raises(ForbiddenError):
        queries.get(submitted.id, actor)  # type: ignore[arg-type]
    with pytest.raises(ForbiddenError):
        queries.list_applications(actor)  # type: ignore[arg-type]


def test_detail_carries_loan_and_override_for_staff_only(
    session: Session, queries: ApplicationQueryService
) -> None:
    application = make_application(session, state="OVERRIDDEN")
    decision = DecisionRepository(session).add(
        make_decision(session, application.id, "AUTO_REJECT")
    )
    session.add(
        Override(
            id=next_id(session, "OVR"),
            application_id=application.id,
            admin_id="u-admin",
            original_outcome="AUTO_REJECT",
            original_decision_id=decision.id,
            reason_code="R-SCR-01",
            comment="Strong repayment history",
            policy_version=1,
            created_at=NOW,
            business_date=TODAY,
        )
    )
    loan = make_loan(session, application.id)
    session.flush()
    staff = queries.get(application.id, ADMIN)
    assert staff.loan_id == loan.id
    assert staff.override is not None
    assert staff.override.comment == "Strong repayment history"
    assert staff.bureau_flags is None
    owner = queries.get(application.id, APPLICANT)
    assert owner.override is None
    assert owner.loan_id == loan.id


def test_decision_comment_is_hidden_from_the_applicant(
    session: Session, queries: ApplicationQueryService
) -> None:
    application = make_application(session)
    DecisionRepository(session).add(
        make_decision(
            session,
            application.id,
            "APPROVE",
            decided_by="u-underwriter",
            decided_by_role="UNDERWRITER",
            comment="Internal: income proof is thin",
        )
    )
    assert queries.get(application.id, ADMIN).decision.comment == "Internal: income proof is thin"
    owner = queries.get(application.id, APPLICANT)
    assert owner.decision.comment is None
    assert all(d.comment is None for d in owner.decisions)


def test_loan_lookup_uses_the_application_id_index(
    session: Session, queries: ApplicationQueryService
) -> None:
    application = make_application(session)
    other = make_application(session)
    loan = make_loan(session, other.id)
    DecisionRepository(session).add(make_decision(session, application.id, "AUTO_APPROVE"))
    DecisionRepository(session).add(make_decision(session, other.id, "AUTO_APPROVE"))
    assert queries.get(application.id, ADMIN).loan_id is None
    assert queries.get(other.id, ADMIN).loan_id == loan.id


def test_reason_code_missing_from_pinned_policy_gets_a_placeholder_message(
    session: Session, queries: ApplicationQueryService
) -> None:
    application = make_application(session)
    DecisionRepository(session).add(
        make_decision(session, application.id, "AUTO_REJECT", reason_codes=["X-UNK-99"])
    )
    detail = queries.get(application.id, ADMIN)
    assert detail.decision.reason_codes[0].internal_description is None
    assert detail.decision.reason_codes[0].customer_message


def test_missing_pinned_policy_version_is_not_found(
    session: Session, queries: ApplicationQueryService, monkeypatch: pytest.MonkeyPatch
) -> None:
    application = make_application(session)
    DecisionRepository(session).add(make_decision(session, application.id, "AUTO_APPROVE"))
    monkeypatch.setattr(PolicyVersionRepository, "get", lambda self, version: None)
    with pytest.raises(NotFoundError):
        queries.get(application.id, ADMIN)


def test_document_counts_follow_document_statuses(
    session: Session, queries: ApplicationQueryService, submitted: ApplicationDetail
) -> None:
    from src.repository.document_repository import DocumentRepository

    repo = DocumentRepository(session)
    repo.update_status(submitted.documents[0].id, DocumentStatus.UPLOADED)
    repo.update_status(submitted.documents[1].id, DocumentStatus.VERIFIED)
    repo.update_status(submitted.documents[2].id, DocumentStatus.REJECTED, "Blurry")
    counts = queries.get(submitted.id, ADMIN).document_counts
    assert (counts.pending, counts.uploaded, counts.verified, counts.rejected) == (1, 1, 1, 1)
    assert counts.total == len(submitted.documents)


def test_list_is_scoped_filtered_newest_first_and_paged(
    session: Session, queries: ApplicationQueryService
) -> None:
    service = ApplicationService(session)
    mine = [service.submit(APPLICANT, command(pan=pan)) for pan in ("TRLPA0002K", "TRLPA0004K")]
    theirs = service.submit(OTHER_APPLICANT, command(product_code="VEHICLE"))

    own = queries.list_applications(APPLICANT)
    assert [item.id for item in own.items] == [item.id for item in reversed(mine)]
    assert own.total == len(mine)
    assert all(item.score is None for item in own.items)

    everything = queries.list_applications(ADMIN)
    assert everything.total == len(mine) + 1
    assert any(item.id == theirs.id and item.score is not None for item in everything.items)

    reviewing = queries.list_applications(UNDERWRITER, states=[ApplicationState.MANUAL_REVIEW])
    assert [item.latest_outcome for item in reviewing.items] == [DecisionOutcome.MANUAL_REVIEW]
    vehicles = queries.list_applications(ADMIN, product_code="VEHICLE")
    assert [item.id for item in vehicles.items] == [theirs.id]
    second = queries.list_applications(ADMIN, limit=1, offset=1)
    assert (len(second.items), second.total, second.offset) == (1, 3, 1)
