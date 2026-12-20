"""E11-S1 AC1-AC3 (F220-F222): seeded applications, automatic share and outcomes per product."""

import json
from collections import Counter

import pytest
from sqlalchemy import text
from sqlalchemy.orm import Session

from src.service.seed.scenario_models import ScenarioFile
from tests.integration.conftest import SEED_DIR, SeededDb

pytestmark = pytest.mark.integration
AUTO = ("AUTO_APPROVE", "AUTO_REJECT")
PRODUCTS = ("PERSONAL", "VEHICLE", "EDUCATION")
OUTCOMES = ("AUTO_APPROVE", "AUTO_REJECT", "MANUAL_REVIEW")


def _applicant_ids() -> set[str]:
    users = json.loads((SEED_DIR / "users.json").read_text())["users"]
    return {u["id"] for u in users if u["role"] == "APPLICANT"}


def _system_decisions(session: Session) -> list[tuple[str, str, str]]:
    rows = session.execute(
        text(
            "SELECT a.id, a.product_code, d.outcome FROM decisions d "
            "JOIN applications a ON a.id = d.application_id WHERE d.decided_by = 'SYSTEM' "
            "ORDER BY a.id"
        )
    ).all()
    return [(r[0], r[1], r[2]) for r in rows]


def test_ac1_applications_created_through_intake_for_the_two_applicants(
    seeded_db: SeededDb, scenarios: ScenarioFile
) -> None:
    session, summary = seeded_db()
    rows = session.execute(
        text("SELECT applicant_id, policy_version, submitted_business_date FROM applications")
    ).all()
    assert 18 <= len(rows) <= 22
    assert len(rows) == len(scenarios.applications) == summary.applications
    assert {r[0] for r in rows} == _applicant_ids()
    assert {r[1] for r in rows} == {1}
    # intake wrote the checklist, the bureau report and the score of every application
    for table in ("bureau_reports", "credit_scores"):
        count = session.execute(
            text(f"SELECT COUNT(DISTINCT application_id) FROM {table}")
        ).scalar()
        assert count == len(rows)
    with_checklist = session.execute(
        text("SELECT COUNT(DISTINCT application_id) FROM documents")
    ).scalar()
    assert with_checklist == len(rows)


def test_ac1_applications_are_backdated_relative_to_the_business_date(
    seeded_db: SeededDb, scenarios: ScenarioFile
) -> None:
    session, summary = seeded_db()
    dates = {
        r[0]: r[1]
        for r in session.execute(text("SELECT id, submitted_business_date FROM applications"))
    }
    assert min(dates.values()) < str(summary.business_date)
    assert max(dates.values()) <= str(summary.business_date)
    assert len(set(dates.values())) > 1
    assert len(dates) == len(scenarios.applications)


def test_ac2_automatic_decisions_are_at_least_sixty_percent(seeded_db: SeededDb) -> None:
    session, _ = seeded_db()
    decisions = _system_decisions(session)
    automatic = [d for d in decisions if d[2] in AUTO]
    assert decisions
    assert len(automatic) * 100 >= 60 * len(decisions)


def test_ac3_every_product_has_every_outcome(seeded_db: SeededDb) -> None:
    session, _ = seeded_db()
    seen = Counter((product, outcome) for _, product, outcome in _system_decisions(session))
    missing = [(p, o) for p in PRODUCTS for o in OUTCOMES if seen[(p, o)] == 0]
    assert missing == []


def test_decisions_match_the_scenario_and_summary(
    seeded_db: SeededDb, scenarios: ScenarioFile
) -> None:
    session, summary = seeded_db()
    decisions = _system_decisions(session)
    expected = Counter(a.expected_outcome.value for a in scenarios.applications)
    assert Counter(d[2] for d in decisions) == expected == Counter(summary.outcomes)


def test_seed_never_logs_identifiers(
    seeded_db: SeededDb, scenarios: ScenarioFile, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level("DEBUG")
    seeded_db()
    logged = caplog.text
    assert "demo seed complete" in logged
    for scenario in scenarios.applications:
        assert scenario.pan.get_secret_value() not in logged
        assert scenario.aadhaar.get_secret_value() not in logged
