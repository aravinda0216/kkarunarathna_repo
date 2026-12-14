"""Design-traced checks on migrations 0001-0004: schema shape, append-only, constraints."""

import re
from enum import StrEnum

import pytest
from sqlalchemy import Engine, text
from sqlalchemy import inspect as sa_inspect
from sqlalchemy.exc import DBAPIError, IntegrityError

from src.types import enums

EXPECTED_TABLES = {
    "users",
    "applicant_profiles",
    "session_tokens",
    "business_date",
    "id_sequences",
    "policy_versions",
    "audit_log",
    "applications",
    "application_state_history",
    "bureau_reports",
    "credit_scores",
    "decisions",
    "documents",
    "loans",
    "instalments",
    "instalment_payments",
    "disbursements",
    "repayments",
    "overrides",
}
APPEND_ONLY = [
    "policy_versions",
    "application_state_history",
    "decisions",
    "instalments",
    "instalment_payments",
    "audit_log",
]
ENUM_COLUMNS: list[tuple[str, str, type[StrEnum]]] = [
    ("users", "role", enums.Role),
    ("applications", "state", enums.ApplicationState),
    ("decisions", "outcome", enums.DecisionOutcome),
    ("documents", "status", enums.DocumentStatus),
    ("loans", "bucket", enums.Bucket),
    ("loans", "state", enums.LoanState),
    ("policy_versions", "status", enums.PolicyStatus),
    ("disbursements", "funding_source", enums.FundingSource),
    ("audit_log", "action", enums.AuditAction),
]
POLICY = (
    "INSERT INTO policy_versions (version, status, schema_version, document, document_sha256, "
    "published_by, published_at, change_note, source) "
    "VALUES (:v, :s, 1, '{}', 'h', 'system', '2026-12-12 00:00:00', 'n', 'SEED')"
)


def test_all_nineteen_tables_exist(engine: Engine) -> None:
    tables = set(sa_inspect(engine).get_table_names()) - {"alembic_version"}
    assert tables == EXPECTED_TABLES


@pytest.mark.parametrize(("table", "column", "enum"), ENUM_COLUMNS)
def test_enum_check_constraints_match_the_enums(
    engine: Engine, table: str, column: str, enum: type[StrEnum]
) -> None:
    with engine.connect() as conn:
        sql = conn.execute(
            text("SELECT sql FROM sqlite_master WHERE type='table' AND name=:t"), {"t": table}
        ).scalar_one()
    match = re.search(rf"\b{column} IN \(([^)]*)\)", sql)
    assert match is not None, (table, column)
    assert set(re.findall(r"'([^']+)'", match.group(1))) == {member.value for member in enum}


@pytest.mark.parametrize("table", APPEND_ONLY)
def test_append_only_tables_have_update_and_delete_triggers(engine: Engine, table: str) -> None:
    with engine.connect() as conn:
        triggers = conn.execute(
            text("SELECT sql FROM sqlite_master WHERE type='trigger' AND tbl_name=:t"), {"t": table}
        ).scalars()
        sql = [statement.upper() for statement in triggers]
    assert any("BEFORE UPDATE" in s for s in sql)
    assert any("BEFORE DELETE" in s for s in sql)
    assert all("RAISE" in s for s in sql)


def _audit_insert(engine: Engine) -> None:
    with engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO audit_log (id, actor_id, action, entity, entity_id, summary, "
                "business_date, created_at) VALUES ('AUD-000001', 'system', 'EOD_RUN', "
                "'application', 'APP-000001', 's', '2026-12-12', '2026-12-12 00:00:00')"
            )
        )


@pytest.mark.parametrize("statement", ["UPDATE audit_log SET summary='x'", "DELETE FROM audit_log"])
def test_audit_log_rejects_update_and_delete(engine: Engine, statement: str) -> None:
    _audit_insert(engine)
    with engine.connect() as conn, pytest.raises(DBAPIError, match="append-only"):
        conn.execute(text(statement))


def test_policy_versions_allow_only_active_to_superseded(engine: Engine) -> None:
    with engine.begin() as conn:
        conn.execute(text(POLICY), {"v": 1, "s": "ACTIVE"})
    with engine.connect() as conn, pytest.raises(DBAPIError, match="append-only"):
        conn.execute(text("UPDATE policy_versions SET change_note='x' WHERE version=1"))
    with engine.connect() as conn, pytest.raises(DBAPIError, match="append-only"):
        conn.execute(text("DELETE FROM policy_versions WHERE version=1"))
    with engine.begin() as conn:
        conn.execute(text("UPDATE policy_versions SET status='SUPERSEDED' WHERE version=1"))
    with engine.connect() as conn, pytest.raises(DBAPIError, match="append-only"):
        conn.execute(text("UPDATE policy_versions SET status='ACTIVE' WHERE version=1"))


def test_second_active_policy_violates_partial_unique_index(engine: Engine) -> None:
    with engine.begin() as conn:
        conn.execute(text(POLICY), {"v": 1, "s": "ACTIVE"})
    with engine.connect() as conn, pytest.raises(IntegrityError, match="UNIQUE"):
        conn.execute(text(POLICY), {"v": 2, "s": "ACTIVE"})
    with engine.begin() as conn:
        conn.execute(text(POLICY), {"v": 2, "s": "SUPERSEDED"})
        conn.execute(text(POLICY), {"v": 3, "s": "SUPERSEDED"})


def test_foreign_keys_are_enforced(engine: Engine) -> None:
    with engine.connect() as conn, pytest.raises(IntegrityError, match="FOREIGN KEY"):
        conn.execute(
            text(
                "INSERT INTO session_tokens (token_hash, user_id, issued_at) "
                "VALUES ('h', 'nope', '2026-12-12 00:00:00')"
            )
        )


def test_enum_check_rejects_unknown_role(engine: Engine) -> None:
    with engine.connect() as conn, pytest.raises(IntegrityError, match="CHECK"):
        conn.execute(
            text(
                "INSERT INTO users (id, display_name, role, created_at) "
                "VALUES ('u-x', 'X', 'BOGUS', '2026-12-12 00:00:00')"
            )
        )


def test_money_columns_are_numeric_14_2_and_rates_5_2(engine: Engine) -> None:
    columns = {c["name"]: str(c["type"]) for c in sa_inspect(engine).get_columns("loans")}
    assert columns["approved_amount"] == "NUMERIC(14, 2)"
    assert columns["annual_rate"] == "NUMERIC(5, 2)"


_PK_ROWS = {
    "policy_versions": (
        "INSERT{m} INTO policy_versions (version, status, schema_version, document, "
        "document_sha256, published_by, published_at, change_note, source) VALUES "
        "(1, 'SUPERSEDED', 1, '{{}}', 'h', 'system', '2026-12-12 00:00:00', 'n', 'SEED')"
    ),
    "application_state_history": (
        "INSERT{m} INTO application_state_history (id, application_id, from_state, to_state, "
        "actor_id, business_date, changed_at) VALUES "
        "('H1', 'A1', NULL, 'SUBMITTED', 'u', '2026-12-12', '2026-12-12 00:00:00')"
    ),
    "decisions": (
        "INSERT{m} INTO decisions (id, application_id, outcome, reason_codes, policy_version, "
        "decided_by, decided_at, business_date) VALUES "
        "('D1', 'A1', 'APPROVE', '[]', 1, 'u', '2026-12-12 00:00:00', '2026-12-12')"
    ),
    "instalments": (
        "INSERT{m} INTO instalments (id, loan_id, instalment_no, due_date, opening_balance, "
        "emi, principal, interest, closing_balance) VALUES "
        "('I1', 'L1', 1, '2026-12-12', 1, 1, 1, 0, 0)"
    ),
    "instalment_payments": (
        "INSERT{m} INTO instalment_payments (id, instalment_id, repayment_id, interest_paid, "
        "principal_paid, created_at) VALUES ('P1', 'I1', 'R1', 0, 1, '2026-12-12 00:00:00')"
    ),
    "audit_log": (
        "INSERT{m} INTO audit_log (id, actor_id, action, entity, entity_id, summary, "
        "business_date, created_at) VALUES ('AUD-000001', 'system', 'EOD_RUN', "
        "'application', 'APP-000001', 's', '2026-12-12', '2026-12-12 00:00:00')"
    ),
}


def test_pk_rows_cover_every_append_only_table() -> None:
    assert set(_PK_ROWS) == set(APPEND_ONLY)


@pytest.mark.parametrize("mode", [" OR REPLACE", "REPLACE"])
@pytest.mark.parametrize("table", APPEND_ONLY)
def test_replace_on_primary_key_conflict_is_rejected(engine: Engine, table: str, mode: str) -> None:
    template = _PK_ROWS[table]
    with engine.connect() as conn:
        conn.execute(text("PRAGMA foreign_keys=OFF"))
        conn.execute(text(template.format(m="")))
        conn.commit()
        statement = (
            template.format(m=mode)
            if mode.strip() == "OR REPLACE"
            else (template.replace("INSERT{m} INTO", "REPLACE INTO"))
        )
        with pytest.raises(DBAPIError, match="append-only"):
            conn.execute(text(statement))
        conn.rollback()
        assert conn.execute(text(f"SELECT count(*) FROM {table}")).scalar() == 1


def test_replace_cannot_displace_the_active_policy(engine: Engine) -> None:
    with engine.begin() as conn:
        conn.execute(text(POLICY), {"v": 1, "s": "ACTIVE"})
    with engine.connect() as conn, pytest.raises(DBAPIError, match="append-only"):
        conn.execute(
            text(POLICY.replace("INSERT INTO", "INSERT OR REPLACE INTO")), {"v": 2, "s": "ACTIVE"}
        )
    with engine.connect() as conn:
        rows = conn.execute(text("SELECT version, status FROM policy_versions")).all()
    assert [tuple(r) for r in rows] == [(1, "ACTIVE")]
