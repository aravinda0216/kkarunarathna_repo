"""E5-S1 AC1, AC3 / F093, F095: application tables and ApplicationRepository.list filters."""

import itertools
import re
from datetime import date
from decimal import Decimal

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DatabaseError, IntegrityError, StatementError
from sqlalchemy.orm import Session

from src.repository.application_repository import ApplicationRepository
from src.repository.base import MoneyColumn
from src.repository.models.application import (
    Application,
    ApplicationStateHistory,
    BureauReport,
    CreditScore,
    Override,
)
from src.repository.models.decision import Decision
from src.repository.models.document import Document
from src.repository.override_repository import OverrideRepository
from src.repository.scoring_repository import ScoringRepository
from src.types.enums import ApplicationState
from src.types.errors import AppendOnlyViolationError
from tests.factories.applications import (
    NOW,
    TODAY,
    make_application,
    make_decision,
    next_id,
    seed_prerequisites,
)

MODELS = [
    Application,
    ApplicationStateHistory,
    BureauReport,
    CreditScore,
    Decision,
    Document,
    Override,
]


@pytest.fixture
def db(session: Session) -> Session:
    seed_prerequisites(session)
    return session


@pytest.mark.parametrize("model", MODELS)
def test_orm_columns_match_the_migrated_table(db: Session, model: type) -> None:
    orm = {c.name for c in model.__table__.columns}  # type: ignore[attr-defined]
    migrated = {r[1] for r in db.execute(text(f"PRAGMA table_info({model.__tablename__})")).all()}  # type: ignore[attr-defined]
    assert orm == migrated


def test_money_columns_are_decimal_only(db: Session) -> None:
    columns = Application.__table__.c
    assert isinstance(columns["amount"].type, MoneyColumn)
    assert isinstance(columns["declared_monthly_income"].type, MoneyColumn)
    for model in MODELS:
        for column in model.__table__.columns:  # type: ignore[attr-defined]
            assert "FLOAT" not in str(column.type).upper()
            assert "REAL" not in str(column.type).upper()


def test_decimal_round_trip_and_float_rejection(db: Session) -> None:
    largest = Decimal("999999999999.99")
    application = make_application(db, amount=largest, declared_monthly_income=Decimal("0.01"))
    db.commit()
    db.expire_all()
    loaded = db.get(Application, application.id)
    assert loaded is not None
    assert loaded.amount == largest
    assert isinstance(loaded.amount, Decimal)
    assert loaded.declared_monthly_income == Decimal("0.01")
    assert re.fullmatch(r"APP-\d{6}", loaded.id)
    assert (loaded.date_of_birth, loaded.created_at) == (date(1986, 3, 1), NOW)
    for bad in (1500.5, 0.1):
        with pytest.raises(StatementError, match="not float"):
            make_application(db, amount=bad)
        db.rollback()


def test_repository_add_get_round_trip(db: Session) -> None:
    repository = ApplicationRepository(db)
    created = make_application(db)
    assert repository.get(created.id) is created
    second = Application(
        **{c.name: getattr(created, c.name) for c in Application.__table__.columns}
    )
    second.id = next_id(db, "APP")
    assert repository.add(second) is second
    assert repository.get("APP-999999") is None


def test_pinned_policy_version_must_exist(db: Session) -> None:
    with pytest.raises(IntegrityError):
        make_application(db, policy_version=99)
    db.rollback()


def test_state_check_constraint(db: Session) -> None:
    with pytest.raises(IntegrityError):
        make_application(db, state="BOGUS")
    db.rollback()


def test_bureau_report_and_score_are_one_per_application(db: Session) -> None:
    scoring = ScoringRepository(db)
    application = make_application(db)
    scoring.add_bureau_report(
        BureauReport(
            id=next_id(db, "BUR"),
            application_id=application.id,
            prior_default=False,
            recent_delinquency=True,
            high_existing_emi=False,
            created_at=NOW,
        )
    )
    db.commit()
    report = scoring.get_bureau_report(application.id)
    assert report is not None
    assert (report.recent_delinquency, report.source) == (
        True,
        "BUREAU_STUB",
    )
    assert scoring.get_bureau_report("APP-999999") is None
    with pytest.raises(IntegrityError):
        scoring.add_bureau_report(
            BureauReport(
                id=next_id(db, "BUR"),
                application_id=application.id,
                prior_default=False,
                recent_delinquency=False,
                high_existing_emi=False,
                created_at=NOW,
            )
        )
    db.rollback()
    inputs = {"age": 40, "flags": {"prior_default": False}, "points": {"base": 600}}
    scoring.add_credit_score(
        CreditScore(
            id=next_id(db, "CSC"),
            application_id=application.id,
            score=810,
            inputs=inputs,
            created_at=NOW,
        )
    )
    db.commit()
    stored = scoring.get_credit_score(application.id)
    assert stored is not None
    assert (stored.score, stored.inputs) == (810, inputs)
    assert scoring.get_credit_score("APP-999999") is None
    with pytest.raises(IntegrityError):
        scoring.add_credit_score(
            CreditScore(
                id=next_id(db, "CSC"),
                application_id=application.id,
                score=1000,
                inputs={},
                created_at=NOW,
            )
        )
    db.rollback()


def test_override_is_one_per_application(db: Session) -> None:
    overrides = OverrideRepository(db)
    application = make_application(db, state="AUTO_REJECTED")
    decision = make_decision(db, application.id, "AUTO_REJECT", reason_codes=["R-SCR-01"])
    db.add(decision)
    db.flush()
    row = Override(
        id=next_id(db, "OVR"),
        application_id=application.id,
        admin_id="u-underwriter",
        original_outcome="AUTO_REJECT",
        original_decision_id=decision.id,
        reason_code="O-OVR-01",
        comment="verified compensating factors",
        policy_version=1,
        created_at=NOW,
        business_date=TODAY,
    )
    assert overrides.add(row) is row
    assert overrides.get_for_application(application.id) is row
    assert overrides.get_for_application("APP-999999") is None
    db.commit()


def _combinations() -> list[tuple[str | None, object, str | None]]:
    state_args: list[object] = [
        None,
        [ApplicationState.AUTO_APPROVED],
        ["AUTO_APPROVED", "MANUAL_REVIEW"],
        (ApplicationState.AUTO_REJECTED, ApplicationState.MANUAL_REVIEW),
        {"AUTO_REJECTED"},
        [ApplicationState.CLOSED],
    ]
    return list(
        itertools.product(
            [None, "u-applicant-1", "u-applicant-2", "nobody"],
            state_args,
            [None, "PERSONAL", "VEHICLE", "EDUCATION"],
        )
    )


def test_list_filters_by_any_combination(db: Session) -> None:
    spec = [
        ("u-applicant-1", "PERSONAL", "AUTO_APPROVED"),
        ("u-applicant-1", "PERSONAL", "MANUAL_REVIEW"),
        ("u-applicant-1", "VEHICLE", "AUTO_APPROVED"),
        ("u-applicant-1", "VEHICLE", "AUTO_REJECTED"),
        ("u-applicant-2", "PERSONAL", "AUTO_APPROVED"),
        ("u-applicant-2", "PERSONAL", "AUTO_REJECTED"),
        ("u-applicant-2", "VEHICLE", "MANUAL_REVIEW"),
        ("u-applicant-2", "VEHICLE", "AUTO_APPROVED"),
    ]
    rows = [
        (make_application(db, applicant_id=u, product_code=p, state=s).id, u, p, s)
        for u, p, s in spec
    ]
    repository = ApplicationRepository(db)
    for applicant, states, product in _combinations():
        wanted = None if states is None else {str(s) for s in states}  # type: ignore[attr-defined]
        expected = sorted(
            i
            for i, u, p, s in rows
            if (applicant is None or u == applicant)
            and (wanted is None or s in wanted)
            and (product is None or p == product)
        )
        got = sorted(a.id for a in repository.list(applicant, states, product))  # type: ignore[arg-type]
        assert got == expected, (applicant, states, product)
    assert len(repository.list()) == 8


def test_list_is_newest_first(db: Session) -> None:
    older = make_application(db, created_at=date_time(1))
    newer = make_application(db, created_at=date_time(2))
    assert [a.id for a in ApplicationRepository(db).list()] == [newer.id, older.id]


def date_time(hour: int):  # type: ignore[no-untyped-def]
    from datetime import datetime

    return datetime(2026, 12, 12, hour, 0, 0)


def test_state_history_is_append_only_and_ordered(db: Session) -> None:
    repository = ApplicationRepository(db)
    application = make_application(db)
    for to_state in ("DOCS_PENDING", "MANUAL_REVIEW"):
        repository.add_history(
            ApplicationStateHistory(
                id=next_id(db, "ASH"),
                application_id=application.id,
                from_state=None,
                to_state=to_state,
                actor_id="u-underwriter",
                business_date=TODAY,
                changed_at=NOW,
            )
        )
    assert [h.to_state for h in repository.list_history(application.id)] == [
        "DOCS_PENDING",
        "MANUAL_REVIEW",
    ]
    assert repository.list_history("APP-999999") == []
    db.commit()
    entry = repository.list_history(application.id)[0]
    entry.to_state = "REJECTED"
    with pytest.raises(AppendOnlyViolationError):
        db.flush()
    db.rollback()
    entry = repository.list_history(application.id)[0]
    db.delete(entry)
    with pytest.raises(AppendOnlyViolationError):
        db.flush()
    db.rollback()
    with pytest.raises(DatabaseError, match="append-only"):
        db.execute(text("UPDATE application_state_history SET to_state = 'CLOSED'"))
    db.rollback()
