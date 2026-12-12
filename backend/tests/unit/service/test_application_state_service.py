"""E5-S1 (component-map) / system-design 3.2: ApplicationStateService.transition."""

from datetime import date

import pytest
from sqlalchemy import text
from sqlalchemy.orm import Session

from src.repository.application_repository import ApplicationRepository
from src.service.application_state_service import ApplicationStateService
from src.service.clock_service import ClockService
from src.types.enums import ApplicationState, Role
from src.types.errors import InvalidStateTransitionError
from src.types.identity import Actor
from tests.factories.applications import make_application, seed_prerequisites

ACTOR = Actor(user_id="u-underwriter", role=Role.UNDERWRITER, display_name="Vikram Rao")


@pytest.fixture
def service(session: Session) -> ApplicationStateService:
    seed_prerequisites(session)
    ClockService(session).initialise(date(2026, 12, 12))
    return ApplicationStateService(session)


def test_valid_transition_updates_state_and_appends_history(
    service: ApplicationStateService, session: Session
) -> None:
    application = make_application(session, state="AUTO_APPROVED")
    entry = service.transition(application, ApplicationState.DOCS_PENDING, ACTOR)
    assert application.state == "DOCS_PENDING"
    assert application.updated_at > application.created_at
    assert (entry.application_id, entry.from_state, entry.to_state) == (
        application.id,
        "AUTO_APPROVED",
        "DOCS_PENDING",
    )
    assert (entry.actor_id, entry.business_date) == ("u-underwriter", date(2026, 12, 12))
    assert entry.id == "ASH-000001"
    assert entry.changed_at == application.updated_at


def test_history_accumulates_one_row_per_transition(
    service: ApplicationStateService, session: Session
) -> None:
    application = make_application(session, state="AUTO_APPROVED")
    service.transition(application, ApplicationState.DOCS_PENDING, ACTOR)
    service.transition(application, ApplicationState.MANUAL_REVIEW, ACTOR)
    history = ApplicationRepository(session).list_history(application.id)
    assert [(h.from_state, h.to_state) for h in history] == [
        ("AUTO_APPROVED", "DOCS_PENDING"),
        ("DOCS_PENDING", "MANUAL_REVIEW"),
    ]


@pytest.mark.parametrize(
    "target",
    [
        ApplicationState.CLOSED,
        ApplicationState.APPROVED,
        ApplicationState.SUBMITTED,
        ApplicationState.DISBURSED,
    ],
)
def test_invalid_transition_changes_nothing(
    service: ApplicationStateService, session: Session, target: ApplicationState
) -> None:
    application = make_application(session, state="DOCS_PENDING")
    updated_at = application.updated_at
    with pytest.raises(InvalidStateTransitionError):
        service.transition(application, target, ACTOR)
    assert application.state == "DOCS_PENDING"
    assert application.updated_at == updated_at
    assert session.execute(text("SELECT COUNT(*) FROM application_state_history")).scalar() == 0
