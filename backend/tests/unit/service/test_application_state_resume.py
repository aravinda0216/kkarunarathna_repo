"""ApplicationStateService owns resume_state and every history row (system-design 3.2).

data-models: resume_state is the state to return to when leaving DOCS_PENDING, NULL otherwise.
"""

import re
from datetime import date
from pathlib import Path

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from src.repository.models.application import ApplicationStateHistory
from src.service.application_state_service import ApplicationStateService
from src.service.clock_service import ClockService
from src.types.enums import ApplicationState, Role
from src.types.errors import InvalidStateTransitionError
from src.types.identity import Actor
from tests.factories.applications import make_application, seed_prerequisites

S = ApplicationState
UNDERWRITER = Actor(user_id="u-underwriter", role=Role.UNDERWRITER, display_name="Vikram Rao")
APPLICANT = Actor(user_id="u-applicant-1", role=Role.APPLICANT, display_name="Asha Rao")
RESUMABLE = [S.AUTO_APPROVED, S.MANUAL_REVIEW, S.OVERRIDDEN]
SERVICE_DIR = Path(__file__).resolve().parents[3] / "src" / "service"


@pytest.fixture
def service(session: Session) -> ApplicationStateService:
    seed_prerequisites(session)
    ClockService(session).initialise(date(2026, 12, 12))
    return ApplicationStateService(session)


def _history(session: Session, application_id: str) -> list[tuple[str | None, str]]:
    rows = session.scalars(
        select(ApplicationStateHistory)
        .where(ApplicationStateHistory.application_id == application_id)
        .order_by(ApplicationStateHistory.id)
    )
    return [(row.from_state, row.to_state) for row in rows]


@pytest.mark.parametrize("origin", RESUMABLE)
def test_entering_docs_pending_records_the_state_to_return_to(
    service: ApplicationStateService, session: Session, origin: ApplicationState
) -> None:
    app = make_application(session, state=origin.value)
    service.transition(app, S.DOCS_PENDING, UNDERWRITER)
    assert (app.state, app.resume_state) == ("DOCS_PENDING", origin.value)


@pytest.mark.parametrize("origin", RESUMABLE)
def test_resume_returns_to_the_stored_state_and_clears_it(
    service: ApplicationStateService, session: Session, origin: ApplicationState
) -> None:
    app = make_application(session, state=origin.value)
    service.transition(app, S.DOCS_PENDING, UNDERWRITER)
    entry = service.resume(app, APPLICANT)
    assert (app.state, app.resume_state) == (origin.value, None)
    assert (entry.from_state, entry.to_state, entry.actor_id) == (
        "DOCS_PENDING",
        origin.value,
        APPLICANT.user_id,
    )


def test_resume_without_a_stored_state_changes_nothing(
    service: ApplicationStateService, session: Session
) -> None:
    app = make_application(session, state="DOCS_PENDING", resume_state=None)
    with pytest.raises(InvalidStateTransitionError):
        service.resume(app, APPLICANT)
    assert (app.state, _history(session, app.id)) == ("DOCS_PENDING", [])


def test_resume_outside_docs_pending_is_refused(
    service: ApplicationStateService, session: Session
) -> None:
    app = make_application(session, state="AUTO_APPROVED")
    with pytest.raises(InvalidStateTransitionError):
        service.resume(app, APPLICANT)
    assert _history(session, app.id) == []


def test_rejecting_from_docs_pending_clears_the_resume_state(
    service: ApplicationStateService, session: Session
) -> None:
    app = make_application(session, state="DOCS_PENDING", resume_state="OVERRIDDEN")
    service.transition(app, S.REJECTED, UNDERWRITER)
    assert (app.state, app.resume_state) == ("REJECTED", None)


def test_record_submitted_writes_the_initial_history_row(
    service: ApplicationStateService, session: Session
) -> None:
    app = make_application(session, state="SUBMITTED")
    entry = service.record_submitted(app, APPLICANT)
    assert (entry.from_state, entry.to_state, entry.actor_id) == (
        None,
        "SUBMITTED",
        "u-applicant-1",
    )
    assert entry.business_date == date(2026, 12, 12)
    assert _history(session, app.id) == [(None, "SUBMITTED")]


def test_record_submitted_refuses_an_application_past_submission(
    service: ApplicationStateService, session: Session
) -> None:
    app = make_application(session, state="SCORED")
    with pytest.raises(InvalidStateTransitionError):
        service.record_submitted(app, APPLICANT)
    assert _history(session, app.id) == []


def test_only_the_state_service_writes_resume_state_or_history() -> None:
    writers = re.compile(r"\.resume_state\s*=(?!=)|add_history\(|ApplicationStateHistory\(")
    offenders = [
        path.name
        for path in sorted(SERVICE_DIR.glob("*.py"))
        if path.name != "application_state_service.py" and writers.search(path.read_text())
    ]
    assert offenders == []
