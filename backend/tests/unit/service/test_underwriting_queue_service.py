"""E6-S2 AC2 / F130: UnderwritingService.queue (EP-21) and the oldest-first query pass-through."""

from datetime import datetime, timedelta

import pytest
from sqlalchemy.orm import Session

from src.repository.application_repository import ApplicationRepository
from src.service.application_query_service import ApplicationQueryService
from src.service.application_service import ApplicationService
from src.service.underwriting_service import QUEUE_STATES, UnderwritingService
from src.types.enums import ApplicationState
from src.types.errors import ForbiddenError, ValidationError
from src.types.identity import Actor
from tests.factories.applications import NOW
from tests.factories.intake import (
    ADMIN,
    APPLICANT,
    OPERATIONS,
    POLICY_MANAGER,
    UNDERWRITER,
    command,
    seed_intake,
)

# One application per state, submitted one hour apart in this order.
STATES = (
    ApplicationState.DOCS_VERIFIED,
    ApplicationState.REJECTED,
    ApplicationState.MANUAL_REVIEW,
    ApplicationState.DOCS_PENDING,
    ApplicationState.OVERRIDDEN,
    ApplicationState.AUTO_REJECTED,
    ApplicationState.AUTO_APPROVED,
    ApplicationState.ACTIVE,
)


def _submitted_at(index: int) -> datetime:
    return NOW - timedelta(hours=len(STATES) - index)


@pytest.fixture
def ids(session: Session) -> list[str]:
    """Application ids in STATES order; state and submission time are set directly."""
    seed_intake(session)
    service = ApplicationService(session)
    repository = ApplicationRepository(session)
    created: list[str] = []
    for index, state in enumerate(STATES):
        detail = service.submit(APPLICANT, command(pan=f"TRLPA{index + 20:04d}K"))
        row = repository.get(detail.id)
        assert row is not None
        row.state = state.value
        row.created_at = _submitted_at(index)
        created.append(detail.id)
    session.flush()
    return created


def _expected(ids: list[str], states: frozenset[ApplicationState]) -> list[str]:
    return [app_id for app_id, state in zip(ids, STATES, strict=True) if state in states]


def test_queue_states_are_the_four_review_states() -> None:
    assert (
        frozenset(
            {
                ApplicationState.MANUAL_REVIEW,
                ApplicationState.AUTO_APPROVED,
                ApplicationState.OVERRIDDEN,
                ApplicationState.DOCS_VERIFIED,
            }
        )
        == QUEUE_STATES
    )


@pytest.mark.parametrize("reader", [UNDERWRITER, ADMIN])
def test_queue_lists_only_queue_states_oldest_first(
    session: Session, ids: list[str], reader: Actor
) -> None:
    page = UnderwritingService(session).queue(reader)
    assert [item.id for item in page.items] == _expected(ids, QUEUE_STATES)
    assert page.total == len(QUEUE_STATES)
    assert all(item.score is not None for item in page.items)
    assert all(item.document_counts.total == item.document_counts.pending for item in page.items)
    submitted = [item.submitted_at for item in page.items]
    assert submitted == sorted(submitted)


def test_queue_status_filter_narrows_within_queue_states(session: Session, ids: list[str]) -> None:
    wanted = frozenset({ApplicationState.DOCS_VERIFIED, ApplicationState.OVERRIDDEN})
    page = UnderwritingService(session).queue(UNDERWRITER, states=wanted)
    assert [item.id for item in page.items] == _expected(ids, wanted)


def test_queue_empty_status_filter_means_every_queue_state(
    session: Session, ids: list[str]
) -> None:
    page = UnderwritingService(session).queue(UNDERWRITER, states=[])
    assert [item.id for item in page.items] == _expected(ids, QUEUE_STATES)


@pytest.mark.parametrize(
    "state", [ApplicationState.DOCS_PENDING, ApplicationState.REJECTED, ApplicationState.ACTIVE]
)
def test_queue_rejects_a_status_outside_the_queue_states(
    session: Session, ids: list[str], state: ApplicationState
) -> None:
    with pytest.raises(ValidationError) as raised:
        UnderwritingService(session).queue(
            UNDERWRITER, states=[ApplicationState.MANUAL_REVIEW, state]
        )
    assert raised.value.errors[0]["field"] == "status"


def test_queue_pages_with_limit_and_offset(session: Session, ids: list[str]) -> None:
    page = UnderwritingService(session).queue(ADMIN, limit=2, offset=1)
    assert [item.id for item in page.items] == _expected(ids, QUEUE_STATES)[1:3]
    assert (page.total, page.limit, page.offset) == (len(QUEUE_STATES), 2, 1)


@pytest.mark.parametrize("actor", [APPLICANT, OPERATIONS, POLICY_MANAGER])
def test_queue_is_forbidden_for_other_roles(session: Session, ids: list[str], actor: Actor) -> None:
    with pytest.raises(ForbiddenError) as raised:
        UnderwritingService(session).queue(actor)
    assert raised.value.required_roles == ["UNDERWRITER", "ADMIN"]


def test_list_applications_passes_oldest_first_through(session: Session, ids: list[str]) -> None:
    queries = ApplicationQueryService(session)
    newest = queries.list_applications(ADMIN, limit=200)
    oldest = queries.list_applications(ADMIN, limit=200, oldest_first=True)
    assert [item.id for item in oldest.items] == ids
    assert [item.id for item in newest.items] == list(reversed(ids))
