"""E11-S1 AC5 (F224): the seed produces identical data on every run, and only when asked to."""

from typing import Any

import pytest
from sqlalchemy import text
from sqlalchemy.orm import Session

from src.config.settings import Settings
from src.service.startup import s90_demo_seed
from tests.integration.conftest import SEED_DIR, SeededDb

pytestmark = pytest.mark.integration
# Every column except wall-clock stamps (*_at), which legitimately differ between runs.
SNAPSHOT_QUERIES = {
    "applications": "SELECT id, applicant_id, product_code, amount, tenure_months, state, "
    "policy_version, pan_masked, aadhaar_masked, age_at_submission, submitted_business_date "
    "FROM applications ORDER BY id",
    "decisions": "SELECT id, application_id, outcome, reason_codes, decided_by, business_date "
    "FROM decisions ORDER BY id",
    "scores": "SELECT id, application_id, score FROM credit_scores ORDER BY id",
    "history": "SELECT id, application_id, from_state, to_state, business_date "
    "FROM application_state_history ORDER BY id",
    "loans": "SELECT id, application_id, state, bucket, dpd, emi, approved_on, disbursed_on, "
    "outstanding_principal, outstanding_interest FROM loans ORDER BY id",
    "instalments": "SELECT loan_id, instalment_no, due_date, interest, principal "
    "FROM instalments ORDER BY loan_id, instalment_no",
    "repayments": "SELECT id, loan_id, amount, business_date FROM repayments ORDER BY id",
    "payments": "SELECT id, instalment_id, repayment_id, interest_paid, principal_paid "
    "FROM instalment_payments ORDER BY id",
    "audit": "SELECT id, actor_id, action, entity, entity_id, summary, business_date "
    "FROM audit_log ORDER BY id",
    "clock": "SELECT business_date, last_eod_business_date FROM business_date",
}


def snapshot(session: Session) -> dict[str, list[Any]]:
    return {
        name: [tuple(row) for row in session.execute(text(sql)).all()]
        for name, sql in SNAPSHOT_QUERIES.items()
    }


def test_ac5_two_fresh_seeds_are_identical(seeded_db: SeededDb) -> None:
    first_session, first_summary = seeded_db()
    second_session, second_summary = seeded_db()
    first, second = snapshot(first_session), snapshot(second_session)
    assert first == second
    assert first_summary == second_summary
    assert all(rows for rows in first.values())


def test_step_skips_when_applications_already_exist(
    seeded_db: SeededDb, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level("INFO")
    session, _ = seeded_db()
    before = snapshot(session)
    s90_demo_seed.run(session, Settings(seed_demo_data=True, seed_dir=str(SEED_DIR)))
    assert snapshot(session) == before
    assert "already holds applications" in caplog.text


def test_step_does_nothing_when_the_flag_is_off(
    session: Session, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level("INFO")
    s90_demo_seed.run(session, Settings(seed_demo_data=False, seed_dir=str(SEED_DIR)))
    assert session.execute(text("SELECT COUNT(*) FROM applications")).scalar() == 0
    assert "demo seed skipped" in caplog.text
