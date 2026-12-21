"""E2-S2 AC1, AC3, AC4 / F034, F037, F038: AuditService."""

import json
import logging
import re
from datetime import date

import pytest
from sqlalchemy import text
from sqlalchemy.orm import Session

from src.config.context import correlation_id_var
from src.config.logging_config import configure_logging
from src.config.settings import Settings
from src.repository.identity_seed import load_identity_seed, seed_identity
from src.service.audit_service import AuditService
from src.service.clock_service import ClockService
from src.types.enums import AuditAction, Role


@pytest.fixture
def audit(session: Session) -> AuditService:
    clock = ClockService(session)
    clock.initialise(date(2026, 12, 12))
    seed_identity(
        session, load_identity_seed(Settings().resolved_seed_dir() / "users.json"), clock.now_utc()
    )
    return AuditService(session)


def test_record_persists_every_field(audit: AuditService, session: Session) -> None:
    token = correlation_id_var.set("corr-1")
    try:
        entry = audit.record(
            "u-admin", Role.ADMIN, AuditAction.LOAN_APPROVED, "loan", "LN-000001", "approved", 1
        )
    finally:
        correlation_id_var.reset(token)
    assert re.fullmatch(r"AUD-\d{6}", entry.id)
    row = session.execute(
        text(
            "SELECT actor_id, actor_role, action, entity, entity_id, summary, policy_version, "
            "correlation_id, business_date, created_at, changes FROM audit_log"
        )
    ).one()
    assert tuple(row[:9]) == (
        "u-admin",
        "ADMIN",
        "LOAN_APPROVED",
        "loan",
        "LN-000001",
        "approved",
        1,
        "corr-1",
        "2026-12-12",
    )
    assert row[9]
    assert row[10] is None


def test_system_actor_has_no_role_and_no_correlation_id(audit: AuditService) -> None:
    entry = audit.record(
        "system", None, AuditAction.POLICY_PUBLISHED, "policy_version", "1", "loaded", None
    )
    assert (entry.actor_role, entry.policy_version, entry.correlation_id) == (None, None, None)
    assert entry.id == "AUD-000001"


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("ABCDE1234F", "XXXXX1234X"),
        ("abcde1234f", "XXXXX1234X"),
        (
            "PAN ABCDE1234F and aadhaar 1234 5678 9012 ok",
            "PAN XXXXX1234X and aadhaar XXXX XXXX 9012 ok",
        ),
        ("123456789012", "XXXX XXXX 9012"),
        ("1234-5678-9012", "XXXX XXXX 9012"),
        ("no pii here", "no pii here"),
    ],
)
def test_summary_is_masked_before_storage(
    audit: AuditService, session: Session, raw: str, expected: str
) -> None:
    audit.record(
        "u-admin", Role.ADMIN, AuditAction.APPLICATION_SUBMITTED, "application", "A", raw, 1
    )
    assert session.execute(text("SELECT summary FROM audit_log")).scalar() == expected
    assert [e.summary for e in audit.query()] == [expected]


def test_changes_are_masked_and_json_safe(audit: AuditService, session: Session) -> None:
    audit.record(
        "u-admin",
        Role.ADMIN,
        AuditAction.DECISION_OVERRIDDEN,
        "application",
        "APP-000001",
        "chg",
        1,
        changes={
            "before": {"pan": "ABCDE1234F", "state": "A"},
            "after": {"note": "id 1234 5678 9012", "n": 1.5},
        },
    )
    stored: str = session.execute(text("SELECT changes FROM audit_log")).scalar_one()
    assert json.loads(stored) == {
        "before": {"state": "A"},
        "after": {"note": "id XXXX XXXX 9012", "n": 1.5},
    }
    assert "ABCDE1234F" not in stored
    assert "1234 5678 9012" not in stored


def test_changes_with_decimals_are_serialised_as_text(audit: AuditService) -> None:
    from decimal import Decimal

    entry = audit.record(
        "u-admin",
        Role.ADMIN,
        AuditAction.EOD_RUN,
        "business_date",
        "1",
        "x",
        None,
        changes={"after": {"amount": Decimal("10.50")}},
    )
    assert entry.changes == {"after": {"amount": "10.50"}}


def test_long_summaries_are_truncated_to_the_column_limit(audit: AuditService) -> None:
    entry = audit.record(
        "u-admin", Role.ADMIN, AuditAction.EOD_RUN, "business_date", "1", "x" * 1500, None
    )
    assert len(entry.summary) == 1000


def test_invalid_action_or_role_is_rejected(audit: AuditService) -> None:
    with pytest.raises(ValueError, match="NOT_AN_ACTION"):
        audit.record("u-admin", Role.ADMIN, "NOT_AN_ACTION", "loan", "1", "x", None)
    with pytest.raises(ValueError, match="KING"):
        audit.record("u-admin", "KING", AuditAction.EOD_RUN, "loan", "1", "x", None)


def _seed_entries(audit: AuditService) -> None:
    plan = [
        ("u-admin", Role.ADMIN, AuditAction.LOAN_APPROVED, "application"),
        ("u-operations", Role.OPERATIONS, AuditAction.LOAN_DISBURSED, "loan"),
        ("u-underwriter", Role.UNDERWRITER, AuditAction.APPLICATION_REJECTED, "application"),
        ("u-admin", Role.ADMIN, AuditAction.DECISION_OVERRIDDEN, "application"),
        ("u-admin", Role.ADMIN, AuditAction.REPAYMENT_POSTED, "loan"),
    ]
    for number, (actor, role, action, entity) in enumerate(plan, start=1):
        audit.record(actor, role, action, entity, f"X-{number}", f"entry {number}", 1)


def _numbers(items: list) -> list[int]:  # type: ignore[type-arg]
    return [int(item.id.split("-")[1]) for item in items]


def test_query_is_newest_first_with_filters_and_paging(audit: AuditService) -> None:
    _seed_entries(audit)
    assert _numbers(audit.query()) == [5, 4, 3, 2, 1]
    assert _numbers(audit.query(entity="application")) == [4, 3, 1]
    assert _numbers(audit.query(actor_id="u-admin")) == [5, 4, 1]
    assert _numbers(audit.query(action=AuditAction.LOAN_DISBURSED)) == [2]
    assert _numbers(audit.query(action="LOAN_DISBURSED")) == [2]
    assert _numbers(audit.query(entity="application", actor_id="u-admin")) == [4, 1]
    assert _numbers(
        audit.query(entity="application", actor_id="u-admin", action="LOAN_APPROVED")
    ) == [1]
    assert _numbers(audit.query(limit=2, offset=2)) == [3, 2]
    assert audit.query(offset=5) == []


def test_query_defaults_to_fifty(audit: AuditService) -> None:
    for number in range(57):
        audit.record(
            "u-admin", Role.ADMIN, AuditAction.EOD_RUN, "business_date", "1", f"b{number}", None
        )
    assert len(audit.query()) == 50
    assert len(audit.query(limit=100)) == 57


def test_query_returns_views_with_actor_names(audit: AuditService) -> None:
    _seed_entries(audit)
    audit.record("system", None, AuditAction.EOD_RUN, "business_date", "1", "eod", None)
    newest, *_, oldest = audit.query()
    assert (newest.actor_id, newest.actor_name, newest.actor_role) == ("system", None, None)
    assert (oldest.actor_name, oldest.actor_role, oldest.action) == (
        "Arjun Kapoor",
        Role.ADMIN,
        AuditAction.LOAN_APPROVED,
    )
    assert oldest.business_date == date(2026, 12, 12)
    assert oldest.created_at is not None


def test_pii_never_reaches_logs_or_query_results(
    audit: AuditService, capsys: pytest.CaptureFixture[str]
) -> None:
    root = logging.getLogger()
    handlers, level = list(root.handlers), root.level
    configure_logging(Settings())
    try:
        audit.record(
            "u-admin", Role.ADMIN, AuditAction.EOD_RUN, "business_date", "1", "ABCDE1234F", None
        )
        logging.getLogger("tests.audit").info("recorded %s", [str(e) for e in audit.query()])
    finally:
        root.handlers[:] = handlers
        root.setLevel(level)
    out = capsys.readouterr().out
    assert "ABCDE1234F" not in out
    assert "XXXXX1234X" in out
    assert all("ABCDE1234F" not in str(entry) for entry in audit.query())
