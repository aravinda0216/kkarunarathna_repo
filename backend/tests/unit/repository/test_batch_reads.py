"""Batch readers return each application's rows, scoped and ordered like the single reads."""

from datetime import timedelta

import pytest
from sqlalchemy.orm import Session

from src.repository.decision_repository import DecisionRepository
from src.repository.document_repository import DocumentRepository
from src.repository.models.application import CreditScore
from src.repository.scoring_repository import ScoringRepository
from src.repository.summary_read_repository import SummaryReadRepository
from tests.factories.admin import seed_admin_world
from tests.factories.applications import NOW, make_application, make_decision, next_id


@pytest.fixture(autouse=True)
def _world(session: Session) -> None:
    seed_admin_world(session)


def test_decisions_by_application_matches_list_for_application(session: Session) -> None:
    first, second, empty = (make_application(session) for _ in range(3))
    later = make_decision(session, first.id, "OVERRIDE", decided_at=NOW + timedelta(hours=1))
    session.add_all(
        [
            later,
            make_decision(session, first.id, "AUTO_REJECT"),
            make_decision(session, second.id, "MANUAL_REVIEW"),
        ]
    )
    session.flush()
    grouped = SummaryReadRepository(session).decisions_by_application(
        [first.id, second.id, empty.id]
    )
    single = DecisionRepository(session)
    assert grouped == {
        key: single.list_for_application(key) for key in (first.id, second.id, empty.id)
    }
    assert [d.outcome for d in grouped[first.id]] == ["AUTO_REJECT", "OVERRIDE"]
    assert SummaryReadRepository(session).decisions_by_application([]) == {}


def test_documents_by_application_are_in_position_order_and_scoped(session: Session) -> None:
    first, second, empty = (make_application(session) for _ in range(3))
    repository = DocumentRepository(session)
    repository.create_checklist(first.id, ["SALARY_SLIP", "PAN_CARD", "BANK_STATEMENT"], NOW)
    repository.create_checklist(second.id, ["PAN_CARD"], NOW)
    grouped = repository.list_for_applications([first.id, second.id, empty.id])
    assert [d.document_type for d in grouped[first.id]] == [
        "SALARY_SLIP",
        "PAN_CARD",
        "BANK_STATEMENT",
    ]
    assert [d.position for d in grouped[first.id]] == [1, 2, 3]
    assert [d.application_id for d in grouped[second.id]] == [second.id]
    assert grouped[empty.id] == []
    assert repository.list_for_application(first.id) == grouped[first.id]
    assert repository.list_for_applications([]) == {}


def test_credit_scores_are_keyed_by_application_and_skip_unscored(session: Session) -> None:
    scored, unscored = make_application(session), make_application(session)
    session.add(
        CreditScore(
            id=next_id(session, "SCO"),
            application_id=scored.id,
            score=712,
            inputs={},
            created_at=NOW,
        )
    )
    session.flush()
    repository = ScoringRepository(session)
    scores = repository.get_credit_scores([scored.id, unscored.id])
    assert {key: score.score for key, score in scores.items()} == {scored.id: 712}
    assert repository.get_credit_scores([]) == {}
