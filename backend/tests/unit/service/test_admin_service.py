"""E10-S1 AC1-AC4 / F198-F201: filter applications and override AUTO_REJECT decisions."""

from datetime import datetime, timedelta
from typing import Any

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from src.repository.models.application import Application, ApplicationStateHistory, Override
from src.repository.models.audit import AuditLogEntry
from src.repository.models.decision import Decision
from src.service.admin_service import AdminService
from src.service.policy_service import PolicyService
from src.types.enums import ApplicationState, AuditAction, Role
from src.types.errors import InvalidStateTransitionError, NotFoundError, ValidationError
from src.types.identity import Actor
from src.types.pagination import PageParams
from tests.factories.admin import ADMIN, BUSINESS_DATE, seed_admin_world
from tests.factories.applications import NOW, make_application, make_decision
from tests.factories.policy import seed_policy_dict

COMMENT = "Salary credit history verified manually"
REASON = "O-OVR-01"
S = ApplicationState
NON_REJECTED_STATES = [state for state in S if state is not S.AUTO_REJECTED]


@pytest.fixture
def service(session: Session) -> AdminService:
    seed_admin_world(session)
    return AdminService(session)


def rejected(session: Session, **fields: Any) -> Application:
    """An AUTO_REJECTED application with the AUTO_REJECT decision that rejected it."""
    app = make_application(session, state="AUTO_REJECTED", **fields)
    session.add(make_decision(session, app.id, "AUTO_REJECT", reason_codes=["R-SCR-01"]))
    session.flush()
    return app


def decided(session: Session, outcome: str = "MANUAL_REVIEW", **fields: Any) -> Application:
    """An application with the SYSTEM decision intake always stores alongside it."""
    app = make_application(session, **fields)
    session.add(make_decision(session, app.id, outcome))
    session.flush()
    return app


def count(session: Session, model: type[Any]) -> int:
    return session.scalar(select(func.count()).select_from(model)) or 0


def write_counts(session: Session) -> dict[str, int]:
    models = (Override, Decision, AuditLogEntry, ApplicationStateHistory)
    return {model.__name__: count(session, model) for model in models}


# --- AC1 / F198: list_applications -------------------------------------------------------


def test_list_returns_every_application_newest_first_with_summary_fields(
    session: Session, service: AdminService
) -> None:
    oldest = decided(session, "AUTO_APPROVE", state="AUTO_APPROVED", created_at=NOW)
    newest = rejected(session, applicant_id="u-applicant-2", created_at=NOW + timedelta(hours=2))
    middle = decided(session, state="MANUAL_REVIEW", created_at=NOW + timedelta(hours=1))

    page = service.list_applications(ADMIN)

    assert [item.id for item in page.items] == [newest.id, middle.id, oldest.id]
    assert page.total == len(page.items)
    first = page.items[0]
    assert (first.applicant_id, first.applicant_name) == ("u-applicant-2", "Rahul Verma")
    assert (first.product_code, first.product_name) == ("PERSONAL", "Personal Loan")
    assert str(first.amount) == "500000.00"
    assert (first.state, first.policy_version) == (S.AUTO_REJECTED, 1)
    assert first.latest_outcome == "AUTO_REJECT"


def test_latest_outcome_is_the_most_recent_decision(
    session: Session, service: AdminService
) -> None:
    overridden = rejected(session)
    session.add(
        make_decision(
            session,
            overridden.id,
            "OVERRIDE",
            decided_at=NOW + timedelta(minutes=5),
            decided_by="x",
        )
    )
    outcomes = {item.id: item.latest_outcome for item in service.list_applications(ADMIN).items}

    assert outcomes == {overridden.id: "OVERRIDE"}


def test_list_filters_by_states_and_product(session: Session, service: AdminService) -> None:
    reject_personal = rejected(session)
    reject_vehicle = rejected(session, product_code="VEHICLE", product_name="Vehicle Loan")
    review_vehicle = decided(
        session, state="MANUAL_REVIEW", product_code="VEHICLE", product_name="Vehicle Loan"
    )

    def ids(**filters: Any) -> set[str]:
        return {item.id for item in service.list_applications(ADMIN, **filters).items}

    assert ids(states=[S.AUTO_REJECTED]) == {reject_personal.id, reject_vehicle.id}
    assert ids(states={S.AUTO_REJECTED, S.MANUAL_REVIEW}) == {
        reject_personal.id,
        reject_vehicle.id,
        review_vehicle.id,
    }
    assert ids(product_code="VEHICLE") == {reject_vehicle.id, review_vehicle.id}
    assert ids(states=[S.AUTO_REJECTED], product_code="VEHICLE") == {reject_vehicle.id}
    assert ids(states=[S.CLOSED]) == set()


def test_list_pages_report_total_of_all_matches(session: Session, service: AdminService) -> None:
    made = [decided(session, created_at=NOW + timedelta(minutes=minute)) for minute in range(5)]
    newest_first = [app.id for app in reversed(made)]

    page = service.list_applications(ADMIN, page=PageParams(limit=2, offset=1))

    assert [item.id for item in page.items] == newest_first[1:3]
    assert (page.total, page.limit, page.offset) == (len(made), 2, 1)


# --- AC2 / F199: override stores Override, Decision and moves the state -------------------


def test_override_moves_to_overridden_and_stores_override_and_decision(
    session: Session, service: AdminService
) -> None:
    app = rejected(session)
    original = session.scalars(select(Decision).where(Decision.application_id == app.id)).one()
    before = write_counts(session)

    result = service.override(app.id, REASON, f"  {COMMENT}  ", ADMIN)

    assert (result.id, result.state) == (app.id, S.OVERRIDDEN)
    assert app.state == "OVERRIDDEN"
    stored = session.scalars(select(Override)).one()
    assert (stored.application_id, stored.admin_id) == (app.id, ADMIN.user_id)
    assert (stored.original_outcome, stored.original_decision_id) == ("AUTO_REJECT", original.id)
    assert (stored.reason_code, stored.comment, stored.policy_version) == (REASON, COMMENT, 1)
    assert isinstance(stored.created_at, datetime)
    assert stored.business_date == BUSINESS_DATE
    assert result.override.id == stored.id
    assert (result.override.reason_code, result.override.comment) == (REASON, COMMENT)
    assert result.override.original_outcome == "AUTO_REJECT"
    new_decision = session.scalars(
        select(Decision).where(Decision.outcome == "OVERRIDE", Decision.application_id == app.id)
    ).one()
    assert new_decision.reason_codes == [REASON]
    assert (new_decision.decided_by, new_decision.decided_by_role) == ("u-admin", "ADMIN")
    assert (new_decision.comment, new_decision.policy_version) == (COMMENT, 1)
    after = write_counts(session)
    assert after == {
        "Override": before["Override"] + 1,
        "Decision": before["Decision"] + 1,
        "AuditLogEntry": before["AuditLogEntry"] + 1,
        "ApplicationStateHistory": before["ApplicationStateHistory"] + 1,
    }
    history = session.scalars(select(ApplicationStateHistory)).one()
    assert (history.from_state, history.to_state, history.actor_id) == (
        "AUTO_REJECTED",
        "OVERRIDDEN",
        "u-admin",
    )


def test_override_then_list_shows_overridden_with_override_outcome(
    session: Session, service: AdminService
) -> None:
    app = rejected(session)
    service.override(app.id, REASON, COMMENT, ADMIN)

    item = service.list_applications(ADMIN, states=[S.OVERRIDDEN]).items[0]

    assert (item.id, item.latest_outcome) == (app.id, "OVERRIDE")


# --- AC3 / F200: audit entry ---------------------------------------------------------------


def test_override_audits_admin_original_decision_reason_and_policy_version(
    session: Session, service: AdminService
) -> None:
    app = rejected(session)
    original = session.scalars(select(Decision)).one()

    service.override(app.id, REASON, COMMENT, ADMIN)

    entry = session.scalars(select(AuditLogEntry)).one()
    assert entry.action == AuditAction.DECISION_OVERRIDDEN
    assert (entry.actor_id, entry.actor_role) == ("u-admin", Role.ADMIN)
    assert (entry.entity, entry.entity_id, entry.policy_version) == ("application", app.id, 1)
    assert entry.business_date == BUSINESS_DATE
    assert isinstance(entry.created_at, datetime)
    assert entry.changes is not None
    assert entry.changes["original_decision"] == "AUTO_REJECT"
    assert entry.changes["original_decision_id"] == original.id
    assert entry.changes["reason_code"] == REASON
    assert entry.changes["policy_version"] == 1
    assert entry.changes["before"] == {"state": "AUTO_REJECTED"}
    assert entry.changes["after"] == {"state": "OVERRIDDEN"}


def test_audit_entry_does_not_carry_the_free_text_comment(
    session: Session, service: AdminService
) -> None:
    app = rejected(session)
    service.override(app.id, REASON, "Applicant PAN ABCDE1234F confirmed in person", ADMIN)

    entry = session.scalars(select(AuditLogEntry)).one()

    assert "ABCDE1234F" not in f"{entry.summary} {entry.changes}"


# --- AC4 / F201: rejected overrides write nothing -----------------------------------------


@pytest.mark.parametrize("state", NON_REJECTED_STATES)
def test_override_of_any_state_but_auto_rejected_raises_and_writes_nothing(
    session: Session, service: AdminService, state: ApplicationState
) -> None:
    # An AUTO_REJECT decision on file proves the state alone decides, not the decision list.
    # DOCS_PENDING -> OVERRIDDEN is legal in the state machine, so only the explicit guard stops it.
    app = make_application(session, state=state.value)
    session.add(make_decision(session, app.id, "AUTO_REJECT"))
    session.flush()
    before = write_counts(session)

    with pytest.raises(InvalidStateTransitionError):
        service.override(app.id, REASON, COMMENT, ADMIN)

    assert write_counts(session) == before
    assert app.state == state.value


def test_override_with_auto_rejected_state_but_no_rejection_decision_raises(
    session: Session, service: AdminService
) -> None:
    app = make_application(session, state="AUTO_REJECTED")
    before = write_counts(session)

    with pytest.raises(InvalidStateTransitionError):
        service.override(app.id, REASON, COMMENT, ADMIN)

    assert write_counts(session) == before


def test_state_error_takes_precedence_over_validation_errors(
    session: Session, service: AdminService
) -> None:
    app = make_application(session, state="MANUAL_REVIEW")

    with pytest.raises(InvalidStateTransitionError):
        service.override(app.id, "X-NOPE-99", "", ADMIN)


def test_second_override_of_the_same_application_is_rejected(
    session: Session, service: AdminService
) -> None:
    app = rejected(session)
    service.override(app.id, REASON, COMMENT, ADMIN)
    before = write_counts(session)

    with pytest.raises(InvalidStateTransitionError):
        service.override(app.id, REASON, COMMENT, ADMIN)

    assert write_counts(session) == before


@pytest.mark.parametrize(
    "comment",
    ["", "   ", "too short", "x" * 1001],
    ids=["empty", "whitespace", "under-10-after-trim", "over-1000"],
)
def test_bad_comment_raises_validation_error_with_field_and_writes_nothing(
    session: Session, service: AdminService, comment: str
) -> None:
    app = rejected(session)
    before = write_counts(session)

    with pytest.raises(ValidationError) as caught:
        service.override(app.id, REASON, comment, ADMIN)

    assert [error["field"] for error in caught.value.errors] == ["comment"]
    assert write_counts(session) == before
    assert app.state == "AUTO_REJECTED"


def test_comment_at_both_length_limits_is_accepted(session: Session, service: AdminService) -> None:
    shortest, longest = rejected(session), rejected(session)

    service.override(shortest.id, REASON, "x" * 10, ADMIN)
    service.override(longest.id, REASON, "y" * 1000, ADMIN)

    assert count(session, Override) == 2


def test_reason_code_outside_pinned_policy_raises_validation_error(
    session: Session, service: AdminService
) -> None:
    app = rejected(session)
    before = write_counts(session)

    with pytest.raises(ValidationError) as caught:
        service.override(app.id, "X-NOPE-99", COMMENT, ADMIN)

    assert [error["field"] for error in caught.value.errors] == ["reason_code"]
    assert write_counts(session) == before


def test_reason_code_is_checked_against_pinned_version_not_active_one(
    session: Session, service: AdminService
) -> None:
    app = rejected(session)  # pinned to version 1
    newer = seed_policy_dict()
    newer["reason_codes"].append(
        {
            "code": "O-OVR-09",
            "internal_description": "Added after submission",
            "customer_message": "Reviewed by an administrator",
        }
    )
    PolicyService(session).publish(newer, "add override code", ADMIN)

    with pytest.raises(ValidationError):
        service.override(app.id, "O-OVR-09", COMMENT, ADMIN)


def test_bad_comment_and_bad_reason_report_both_fields(
    session: Session, service: AdminService
) -> None:
    app = rejected(session)

    with pytest.raises(ValidationError) as caught:
        service.override(app.id, "X-NOPE-99", "", ADMIN)

    assert {error["field"] for error in caught.value.errors} == {"comment", "reason_code"}


def test_override_of_unknown_application_raises_not_found(service: AdminService) -> None:
    with pytest.raises(NotFoundError):
        service.override("APP-999999", REASON, COMMENT, Actor(**ADMIN.model_dump()))
