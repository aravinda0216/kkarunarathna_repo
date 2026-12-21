"""E11-S1 AC4 (F223): backdated ACTIVE loans cover every bucket after the startup EOD run."""

from datetime import timedelta

import pytest
from sqlalchemy import text

from src.service.seed.scenario_models import ScenarioFile
from src.types.enums import Bucket
from tests.integration.conftest import SeededDb

pytestmark = pytest.mark.integration
# Mid-bucket targets keep this much slack against month-length drift (risk register).
MIN_SLACK_DAYS = 8
BUCKET_RANGES = {
    Bucket.CURRENT: (0, 0),
    Bucket.DPD_30: (1, 30),
    Bucket.DPD_60: (31, 60),
    Bucket.DPD_90: (61, 90),
    Bucket.NPA: (91, 10_000),
}


def test_ac4_every_bucket_has_an_active_loan(seeded_db: SeededDb, scenarios: ScenarioFile) -> None:
    session, summary = seeded_db()
    rows = session.execute(text("SELECT state, bucket FROM loans")).all()
    assert {r[0] for r in rows} == {"ACTIVE"}
    assert {r[1] for r in rows} == {b.value for b in Bucket}
    expected_loans = [a for a in scenarios.applications if a.loan is not None]
    assert len(rows) == len(expected_loans) == summary.loans


def test_loans_land_in_the_bucket_the_scenario_names(
    seeded_db: SeededDb, scenarios: ScenarioFile
) -> None:
    session, summary = seeded_db()
    rows = session.execute(
        text(
            "SELECT a.product_code, a.pan_masked, l.bucket FROM loans l "
            "JOIN applications a ON a.id = l.application_id"
        )
    ).all()
    expected = sorted(a.loan.expected_bucket.value for a in scenarios.applications if a.loan)
    assert sorted(r[2] for r in rows) == expected
    assert summary.buckets == {b: expected.count(b) for b in set(expected)}


def test_dpd_sits_inside_its_bucket_with_slack(seeded_db: SeededDb) -> None:
    session, _ = seeded_db()
    for bucket, dpd in session.execute(text("SELECT bucket, dpd FROM loans")).all():
        low, high = BUCKET_RANGES[Bucket(bucket)]
        assert low <= dpd <= high
        if bucket not in (Bucket.CURRENT, Bucket.NPA):
            assert dpd - low >= MIN_SLACK_DAYS
            assert high - dpd >= MIN_SLACK_DAYS


def test_delinquent_seeded_loans_carry_overdue_interest(seeded_db: SeededDb) -> None:
    session, _ = seeded_db()
    rows = session.execute(text("SELECT dpd, outstanding_interest FROM loans")).all()
    assert all((dpd == 0) or interest > 0 for dpd, interest in rows)
    assert any(interest > 0 for _, interest in rows)


def test_loans_are_backdated_through_the_services(
    seeded_db: SeededDb, scenarios: ScenarioFile
) -> None:
    session, summary = seeded_db()
    approvals = sorted(
        (summary.business_date + timedelta(days=a.loan.approve_day_offset)).isoformat()
        for a in scenarios.applications
        if a.loan
    )
    rows = session.execute(text("SELECT approved_on, disbursed_on FROM loans")).all()
    assert sorted(r[0] for r in rows) == approvals
    assert [r[0] for r in rows] == [r[1] for r in rows]
    assert min(approvals) < summary.business_date.isoformat()
    disbursements = session.execute(text("SELECT COUNT(*) FROM disbursements")).scalar()
    assert disbursements == len(rows)


def test_repayments_and_schedules_come_from_the_services(
    seeded_db: SeededDb, scenarios: ScenarioFile
) -> None:
    session, _ = seeded_db()
    posted = sum(len(a.loan.repayments) for a in scenarios.applications if a.loan)
    assert session.execute(text("SELECT COUNT(*) FROM repayments")).scalar() == posted
    tenure = sum(a.tenure_months for a in scenarios.applications if a.loan)
    assert session.execute(text("SELECT COUNT(*) FROM instalments")).scalar() == tenure
    assert session.execute(text("SELECT COUNT(*) FROM instalment_payments")).scalar_one() >= posted


def test_clock_ends_on_the_business_date_with_the_eod_stamped(seeded_db: SeededDb) -> None:
    session, summary = seeded_db()
    view = session.execute(
        text("SELECT business_date, last_eod_business_date FROM business_date")
    ).one()
    assert view[0] == view[1] == summary.business_date.isoformat()
