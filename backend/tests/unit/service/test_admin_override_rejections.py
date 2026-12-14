"""E10-S1 AC4 / F201: rejected overrides raise and write nothing."""

from typing import Any

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from src.repository.models.application import Application, ApplicationStateHistory, Override
from src.repository.models.audit import AuditLogEntry
from src.repository.models.decision import Decision
from src.service.admin_service import AdminService
from src.service.policy_service import PolicyService
from src.types.enums import ApplicationState
from src.types.errors import InvalidStateTransitionError, NotFoundError, ValidationError
from src.types.identity import Actor
from tests.factories.admin import ADMIN, seed_admin_world
from tests.factories.applications import make_application, make_decision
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
