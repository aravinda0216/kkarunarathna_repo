"""E6-S2 AC2 / F130: ApplicationRepository.list can return the oldest application first."""

from datetime import timedelta

import pytest
from sqlalchemy.orm import Session

from src.repository.application_repository import ApplicationRepository
from src.repository.models.application import Application
from tests.factories.applications import NOW, make_application, seed_prerequisites


@pytest.fixture
def submitted(session: Session) -> list[Application]:
    """Three applications: the second and third share a submission time (id breaks the tie)."""
    seed_prerequisites(session)
    return [
        make_application(session, created_at=NOW - timedelta(days=2)),
        make_application(session, created_at=NOW),
        make_application(session, created_at=NOW),
    ]


def test_list_defaults_to_newest_first(session: Session, submitted: list[Application]) -> None:
    rows = ApplicationRepository(session).list()
    assert [row.id for row in rows] == [submitted[2].id, submitted[1].id, submitted[0].id]


def test_list_oldest_first_orders_by_submission_then_id(
    session: Session, submitted: list[Application]
) -> None:
    rows = ApplicationRepository(session).list(oldest_first=True)
    assert [row.id for row in rows] == [row.id for row in submitted]


def test_oldest_first_keeps_the_state_filter(
    session: Session, submitted: list[Application]
) -> None:
    submitted[1].state = "DOCS_VERIFIED"
    session.flush()
    rows = ApplicationRepository(session).list(states=["AUTO_APPROVED"], oldest_first=True)
    assert [row.id for row in rows] == [submitted[0].id, submitted[2].id]
