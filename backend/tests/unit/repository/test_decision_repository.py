"""E5-S1 AC2 / F094: decisions are append-only; the repository offers add + list only."""

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DatabaseError
from sqlalchemy.orm import Session

from src.repository.decision_repository import DecisionRepository
from src.repository.models.decision import Decision
from src.types.errors import AppendOnlyViolationError
from tests.factories.applications import make_application, make_decision, seed_prerequisites


@pytest.fixture
def repository(session: Session) -> DecisionRepository:
    seed_prerequisites(session)
    return DecisionRepository(session)


def test_public_api_is_add_and_list_for_application(repository: DecisionRepository) -> None:
    names = sorted(
        n for n in dir(repository) if not n.startswith("_") and callable(getattr(repository, n))
    )
    assert names == ["add", "list_for_application"]


def test_list_for_application_is_oldest_first_and_scoped(
    repository: DecisionRepository, session: Session
) -> None:
    first, second = make_application(session), make_application(session)
    made = [make_decision(session, first.id, o) for o in ("AUTO_REJECT", "OVERRIDE", "APPROVE")]
    made.append(make_decision(session, second.id, "MANUAL_REVIEW"))
    for decision in made:
        assert repository.add(decision) is decision
    session.commit()
    assert [d.id for d in repository.list_for_application(first.id)] == [d.id for d in made[:3]]
    assert [d.outcome for d in repository.list_for_application(first.id)] == [
        "AUTO_REJECT",
        "OVERRIDE",
        "APPROVE",
    ]
    assert [d.id for d in repository.list_for_application(second.id)] == [made[3].id]
    assert repository.list_for_application("APP-999999") == []


def test_reason_codes_round_trip_as_a_list(
    repository: DecisionRepository, session: Session
) -> None:
    application = make_application(session)
    decision = make_decision(
        session, application.id, "AUTO_APPROVE", reason_codes=["A-OK-01", "R-SCR-02"]
    )
    repository.add(decision)
    session.commit()
    session.expire_all()
    loaded = repository.list_for_application(application.id)[0]
    assert loaded.reason_codes == ["A-OK-01", "R-SCR-02"]
    assert loaded.decided_by == "SYSTEM"


@pytest.mark.parametrize("attribute", ["comment", "reason_codes"])
def test_orm_update_raises(
    repository: DecisionRepository, session: Session, attribute: str
) -> None:
    application = make_application(session)
    decision = repository.add(make_decision(session, application.id, "AUTO_REJECT"))
    session.commit()
    stored = session.get(Decision, decision.id)
    assert stored is not None
    setattr(stored, attribute, "tampered" if attribute == "comment" else ["X-XXX-99"])
    with pytest.raises(AppendOnlyViolationError):
        session.flush()
    session.rollback()


def test_orm_delete_raises(repository: DecisionRepository, session: Session) -> None:
    application = make_application(session)
    decision = repository.add(make_decision(session, application.id, "AUTO_REJECT"))
    session.commit()
    session.delete(session.get(Decision, decision.id))
    with pytest.raises(AppendOnlyViolationError):
        session.flush()
    session.rollback()


def test_raw_sql_mutation_aborts_with_the_trigger_message(
    repository: DecisionRepository, session: Session
) -> None:
    application = make_application(session)
    decision = repository.add(make_decision(session, application.id, "AUTO_REJECT"))
    session.commit()
    statements = [
        "UPDATE decisions SET outcome='APPROVE'",
        "DELETE FROM decisions",
        "INSERT OR REPLACE INTO decisions (id, application_id, outcome, reason_codes, "
        f"policy_version, decided_by, decided_at, business_date) VALUES ('{decision.id}', "
        f"'{application.id}', 'APPROVE', '[]', 1, 'x', '2026-01-01T00:00:00', '2026-01-01')",
    ]
    for statement in statements:
        with pytest.raises(DatabaseError, match="append-only"):
            session.execute(text(statement))
        session.rollback()
    assert [d.outcome for d in repository.list_for_application(application.id)] == ["AUTO_REJECT"]
