"""E3-S3 AC1-AC5 / F063-F068: PolicyService reads, publishes, audits and lists versions."""

import copy
import hashlib
import json
from datetime import UTC, date, datetime, timedelta
from typing import Any
from unittest import mock

import pytest
from sqlalchemy import text
from sqlalchemy.orm import Session

from src.config.settings import Settings
from src.domain.policy_validator import validate_policy
from src.repository.identity_seed import load_identity_seed, seed_identity
from src.repository.policy_seed import seed_policy_v1
from src.repository.policy_version_repository import PolicyVersionRepository
from src.service.audit_service import AuditService
from src.service.clock_service import ClockService
from src.service.policy_service import PolicyService
from src.types.enums import PolicySource, PolicyStatus, Role
from src.types.errors import NotFoundError, ValidationError
from src.types.identity import Actor
from src.types.policy_document import PolicyDocument
from tests.factories.policy import edited_policy, seed_policy_dict

PM = Actor(user_id="u-policy-manager", role=Role.POLICY_MANAGER, display_name="Priya Nair")
ADMIN = Actor(user_id="u-admin", role=Role.ADMIN, display_name="Arjun Kapoor")
PAN, AADHAAR = "ABCDE1234F", "123456789012"


@pytest.fixture
def service(session: Session) -> PolicyService:
    clock = ClockService(session)
    clock.initialise(date(2027, 2, 3))
    settings = Settings()
    seed_identity(
        session, load_identity_seed(settings.resolved_seed_dir() / "users.json"), clock.now_utc()
    )
    seed_policy_v1(session, settings.resolved_seed_dir() / "policy-v1.json", clock.now_utc())
    session.flush()
    return PolicyService(session)


def version_rows(session: Session) -> list[dict[str, Any]]:
    result = session.execute(text("SELECT * FROM policy_versions ORDER BY version"))
    return [dict(row._mapping) for row in result]


def audit_rows(session: Session, action: str | None = None) -> list[dict[str, Any]]:
    query = "SELECT * FROM audit_log" + (f" WHERE action = '{action}'" if action else "")
    return [dict(row._mapping) for row in session.execute(text(query + " ORDER BY id"))]


def product_map(document: PolicyDocument) -> dict[str, dict[str, Any]]:
    return {p["code"]: p for p in document.model_dump(mode="json")["products"]}


def error_set(error: ValidationError) -> set[tuple[Any, Any, Any]]:
    return {(e["product_code"], e["field"], e["message"]) for e in error.errors}


# ---- AC1: reads -------------------------------------------------------------------------


def test_get_active_returns_the_seeded_version_one(service: PolicyService) -> None:
    active = service.get_active()
    assert active.version == 1  # type: ignore[attr-defined]
    assert active.status == PolicyStatus.ACTIVE  # type: ignore[attr-defined]
    assert active.published_by == "system"  # type: ignore[attr-defined]
    assert active.source == PolicySource.SEED  # type: ignore[attr-defined]
    document = active.document  # type: ignore[attr-defined]
    assert document == PolicyDocument.model_validate(seed_policy_dict())
    assert [p.code for p in document.products] == ["PERSONAL", "VEHICLE", "EDUCATION"]
    assert len(document.reason_codes) == 11


def test_get_version_returns_the_same_snapshot_as_get_active(service: PolicyService) -> None:
    historic = service.get_version(1)
    assert historic.model_dump(mode="json") == service.get_active().model_dump(mode="json")


@pytest.mark.parametrize("version", [999, 2, 10**6, 0, -1])
def test_unknown_versions_raise_not_found(service: PolicyService, version: int) -> None:
    with pytest.raises(NotFoundError) as caught:
        service.get_version(version)
    assert caught.value.code == "NOT_FOUND"
    assert str(version) in str(caught.value)


def test_reads_write_nothing(service: PolicyService, session: Session) -> None:
    service.get_active()
    service.get_version(1)
    service.list_history()
    assert not session.new
    assert not session.dirty
    assert not session.deleted
    assert len(version_rows(session)) == 1
    assert audit_rows(session) == []


# ---- AC2: publish -----------------------------------------------------------------------


def test_publish_supersedes_the_active_version_and_keeps_old_snapshots(
    service: PolicyService, session: Session
) -> None:
    before = version_rows(session)[0]
    document = edited_policy(min_monthly_income="30000.00")
    start = datetime.now(UTC).replace(tzinfo=None) - timedelta(seconds=2)
    result = service.publish(document, "Raise min income", PM)
    end = datetime.now(UTC).replace(tzinfo=None) + timedelta(seconds=2)
    assert result.version == 2  # type: ignore[attr-defined]
    assert result.status == PolicyStatus.ACTIVE  # type: ignore[attr-defined]
    assert result.published_by == "u-policy-manager"  # type: ignore[attr-defined]
    assert result.published_by_name == "Priya Nair"  # type: ignore[attr-defined]
    assert result.change_note == "Raise min income"  # type: ignore[attr-defined]
    assert result.source == PolicySource.EDITOR  # type: ignore[attr-defined]
    rows = {row["version"]: row for row in version_rows(session)}
    assert (rows[1]["status"], rows[2]["status"]) == ("SUPERSEDED", "ACTIVE")
    for column in (
        "document",
        "document_sha256",
        "published_by",
        "published_at",
        "change_note",
        "source",
        "schema_version",
    ):
        assert rows[1][column] == before[column]
    stored = json.loads(rows[2]["document"])
    assert PolicyDocument.model_validate(stored) == PolicyDocument.model_validate(document)
    assert (
        rows[2]["document_sha256"]
        == hashlib.sha256(
            json.dumps(stored, sort_keys=True, separators=(",", ":")).encode()
        ).hexdigest()
    )
    assert (rows[2]["source"], rows[2]["schema_version"]) == ("EDITOR", 1)
    published_at = datetime.fromisoformat(str(rows[2]["published_at"]))
    assert start <= published_at <= end
    active = service.get_active()
    assert active.version == 2  # type: ignore[attr-defined]
    assert product_map(active.document)["PERSONAL"]["min_monthly_income"] == "30000.00"  # type: ignore[attr-defined]
    old = service.get_version(1)
    assert product_map(old.document)["PERSONAL"]["min_monthly_income"] == "25000.00"  # type: ignore[attr-defined]


def test_publish_accepts_a_policy_document_object(service: PolicyService) -> None:
    document = PolicyDocument.model_validate(edited_policy(min_monthly_income="26500.00"))
    result = service.publish(document, "typed", PM)
    assert result.document == document  # type: ignore[attr-defined]


def test_versions_stay_contiguous_with_one_active(service: PolicyService, session: Session) -> None:
    for index, income in enumerate(("30000.00", "31000.00", "32000.00")):
        service.publish(edited_policy(min_monthly_income=income), f"bump {index}", PM)
    rows = version_rows(session)
    assert [row["version"] for row in rows] == [1, 2, 3, 4]
    assert [row["status"] for row in rows] == ["SUPERSEDED"] * 3 + ["ACTIVE"]


@pytest.mark.parametrize(
    ("label", "target"),
    [("insert", (PolicyVersionRepository, "add")), ("audit", (AuditService, "record"))],
)
def test_a_failure_inside_publish_leaves_nothing_behind(
    service: PolicyService, session: Session, label: str, target: tuple[type, str]
) -> None:
    session.commit()
    with (
        mock.patch.object(target[0], target[1], side_effect=RuntimeError(f"forced {label}")),
        pytest.raises(RuntimeError),
    ):
        service.publish(edited_policy(min_monthly_income="31000.00"), "will fail", PM)
    session.rollback()
    rows = version_rows(session)
    assert [(r["version"], r["status"]) for r in rows] == [(1, "ACTIVE")]
    assert audit_rows(session) == []


def test_publish_never_commits(service: PolicyService, session: Session) -> None:
    session.commit()
    service.publish(edited_policy(min_monthly_income="31000.00"), "uncommitted", PM)
    session.rollback()
    assert [(r["version"], r["status"]) for r in version_rows(session)] == [(1, "ACTIVE")]
    assert audit_rows(session) == []


# ---- AC2: validation (F065) -------------------------------------------------------------


def assert_nothing_written(session: Session, service: PolicyService) -> None:
    assert [r["version"] for r in version_rows(session)] == [1]
    assert audit_rows(session) == []
    assert not session.new
    assert service.get_active().version == 1  # type: ignore[attr-defined]


def test_an_invalid_document_reports_every_error(service: PolicyService, session: Session) -> None:
    document = edited_policy(auto_reject_score=750, required_documents=[])
    with pytest.raises(ValidationError) as caught:
        service.publish(document, "invalid", PM)
    expected = {
        (
            "PERSONAL",
            "auto_reject_score",
            "Auto-reject score must be less than auto-approve score",
        ),
        ("PERSONAL", "required_documents", "At least one required document is needed"),
    }
    assert error_set(caught.value) == expected
    assert len(caught.value.errors) == 2
    assert error_set(caught.value) == {
        (e.product_code, e.field, e.message) for e in validate_policy(document)
    }
    assert_nothing_written(session, service)


def test_eight_distinct_errors_are_all_collected(service: PolicyService, session: Session) -> None:
    document = edited_policy(
        min_age=60,
        max_age=58,
        min_amount="2000000.00",
        min_tenure_months=60,
        max_tenure_months=12,
        annual_rate="0.00",
        auto_approve_score=1000,
    )
    document["products"][1]["code"] = "PERSONAL"
    document["reason_codes"] = [r for r in document["reason_codes"] if r["code"] != "R-SCR-02"] + [
        document["reason_codes"][0]
    ]
    with pytest.raises(ValidationError) as caught:
        service.publish(document, "invalid", PM)
    assert error_set(caught.value) == {
        ("PERSONAL", "min_age", "Minimum age must be less than maximum age"),
        ("PERSONAL", "min_amount", "Minimum amount must be less than maximum amount"),
        ("PERSONAL", "min_tenure_months", "Minimum tenure must be less than maximum tenure"),
        ("PERSONAL", "auto_approve_score", "Score must be between 300 and 900"),
        ("PERSONAL", "annual_rate", "Rate must be greater than 0"),
        ("PERSONAL", "code", "Product code must be unique"),
        (None, "reason_codes", "Code already exists: A-OK-01"),
        (None, "reason_codes", "Required reason code missing: R-SCR-02"),
    }
    assert len(caught.value.errors) == 8
    assert_nothing_written(session, service)


def test_shape_errors_are_reported_not_raised(service: PolicyService, session: Session) -> None:
    with pytest.raises(ValidationError) as caught:
        service.publish(edited_policy(min_monthly_income="abc", min_age="abc"), "shape", PM)
    assert {e["field"] for e in caught.value.errors} == {"min_monthly_income", "min_age"}
    assert_nothing_written(session, service)


@pytest.mark.parametrize(
    "document", [{}, {"schema_version": 1, "products": [], "reason_codes": []}, ["not", "a", "doc"]]
)
def test_empty_or_malformed_documents_are_refused(
    service: PolicyService, session: Session, document: Any
) -> None:
    with pytest.raises(ValidationError):
        service.publish(document, "empty", PM)
    assert_nothing_written(session, service)


@pytest.mark.parametrize("note", ["", "   ", "x" * 501, "\n\t ", " " * 10 + "x" * 501])
def test_change_notes_outside_1_to_500_after_trim_are_refused(
    service: PolicyService, session: Session, note: str
) -> None:
    with pytest.raises(ValidationError) as caught:
        service.publish(edited_policy(), note, PM)
    assert [e["field"] for e in caught.value.errors] == ["change_note"]
    assert_nothing_written(session, service)


def test_change_note_and_document_errors_are_reported_together(
    service: PolicyService,
) -> None:
    with pytest.raises(ValidationError) as caught:
        service.publish(edited_policy(required_documents=[]), "", PM)
    assert {e["field"] for e in caught.value.errors} == {"required_documents", "change_note"}


def test_change_note_boundaries_are_accepted_and_trimmed(
    service: PolicyService, session: Session
) -> None:
    trimmed = service.publish(edited_policy(min_monthly_income="26000.00"), "  Trim me  ", PM)
    assert trimmed.change_note == "Trim me"  # type: ignore[attr-defined]
    shortest = service.publish(edited_policy(min_monthly_income="26500.00"), "a", PM)
    assert shortest.change_note == "a"  # type: ignore[attr-defined]
    longest = service.publish(edited_policy(min_monthly_income="27000.00"), "y" * 500, PM)
    assert longest.change_note == "y" * 500  # type: ignore[attr-defined]
    assert longest.version == 4  # type: ignore[attr-defined]
    assert [r["version"] for r in version_rows(session)] == [1, 2, 3, 4]


# ---- AC3: audit (F066) ------------------------------------------------------------------


def test_publish_writes_one_policy_published_entry(
    service: PolicyService, session: Session
) -> None:
    note = "Raise PERSONAL minimum income to 30000"
    service.publish(edited_policy(min_monthly_income="30000.00"), note, PM)
    (entry,) = audit_rows(session, "POLICY_PUBLISHED")
    assert (entry["actor_id"], entry["actor_role"], entry["policy_version"]) == (
        "u-policy-manager",
        "POLICY_MANAGER",
        2,
    )
    assert (entry["entity"], entry["entity_id"]) == ("policy_version", "2")
    assert note in entry["summary"]
    assert json.loads(entry["changes"]) == {"change_note": note, "superseded_version": 1}
    assert str(entry["business_date"]) == "2027-02-03"


def test_failed_publish_writes_no_audit_entry_and_each_success_one(
    service: PolicyService, session: Session
) -> None:
    with pytest.raises(ValidationError):
        service.publish(edited_policy(required_documents=[]), "bad", PM)
    assert audit_rows(session) == []
    service.publish(edited_policy(min_monthly_income="31000.00"), "second", PM)
    service.publish(edited_policy(min_monthly_income="32000.00"), "third", ADMIN)
    entries = audit_rows(session, "POLICY_PUBLISHED")
    assert [(e["policy_version"], e["entity_id"]) for e in entries] == [(2, "2"), (3, "3")]
    assert [(e["actor_id"], e["actor_role"]) for e in entries] == [
        ("u-policy-manager", "POLICY_MANAGER"),
        ("u-admin", "ADMIN"),
    ]


def test_pii_in_a_change_note_is_masked_in_the_audit_row(
    service: PolicyService, session: Session
) -> None:
    service.publish(
        edited_policy(min_monthly_income="32000.00"),
        f"ticket from {PAN} aadhaar {AADHAAR} / 1234 5678 9012",
        PM,
    )
    blob = json.dumps({k: str(v) for k, v in audit_rows(session, "POLICY_PUBLISHED")[-1].items()})
    for raw in (PAN, PAN.lower(), AADHAAR, "1234 5678 9012"):
        assert raw not in blob


# ---- AC4: history (F067) ----------------------------------------------------------------


def test_history_lists_newest_first_without_documents(
    service: PolicyService, session: Session
) -> None:
    service.publish(edited_policy(min_monthly_income="30000.00"), "second version", PM)
    service.publish(edited_policy(min_monthly_income="31000.00"), "third version", PM)
    history = service.list_history()
    assert [h.version for h in history] == [3, 2, 1]
    assert [h.status for h in history] == [
        PolicyStatus.ACTIVE,
        PolicyStatus.SUPERSEDED,
        PolicyStatus.SUPERSEDED,
    ]
    assert [h.published_by for h in history] == ["u-policy-manager", "u-policy-manager", "system"]
    assert [h.published_by_name for h in history] == ["Priya Nair", "Priya Nair", None]
    assert [h.change_note for h in history] == [
        "third version",
        "second version",
        "Initial policy loaded from policy-v1.json",
    ]
    assert [h.source for h in history] == [
        PolicySource.EDITOR,
        PolicySource.EDITOR,
        PolicySource.SEED,
    ]
    stamps = [h.published_at for h in history]
    assert stamps[0] >= stamps[1] >= stamps[2]
    assert all("document" not in h.model_dump() for h in history)
    assert not session.dirty


# ---- AC5: a fourth product is data (F068) -----------------------------------------------


def gold_product() -> dict[str, Any]:
    gold: dict[str, Any] = copy.deepcopy(seed_policy_dict()["products"][0])
    gold.update(
        code="GOLD",
        name="Gold Loan",
        min_monthly_income="40000.00",
        min_age=23,
        max_age=60,
        min_amount="25000.00",
        max_amount="500000.00",
        min_tenure_months=6,
        max_tenure_months=36,
        annual_rate="11.25",
        auto_approve_score=740,
        auto_reject_score=590,
        required_documents=[
            {"document_type": "ID_PROOF", "label": "ID proof"},
            {"document_type": "GOLD_VALUATION", "label": "Gold valuation certificate"},
        ],
    )
    return gold


def test_a_new_product_appears_in_the_active_policy(service: PolicyService) -> None:
    document = seed_policy_dict()
    document["products"].append(gold_product())
    assert validate_policy(document) == []
    service.publish(document, "Add GOLD", PM)
    active = service.get_active()
    assert [p.code for p in active.document.products] == [  # type: ignore[attr-defined]
        "PERSONAL",
        "VEHICLE",
        "EDUCATION",
        "GOLD",
    ]
    gold = product_map(active.document)["GOLD"]  # type: ignore[attr-defined]
    assert (gold["name"], gold["annual_rate"], gold["min_monthly_income"]) == (
        "Gold Loan",
        "11.25",
        "40000.00",
    )
    assert [d["document_type"] for d in gold["required_documents"]] == [
        "ID_PROOF",
        "GOLD_VALUATION",
    ]
    old = service.get_version(1)
    assert [p.code for p in old.document.products] == ["PERSONAL", "VEHICLE", "EDUCATION"]  # type: ignore[attr-defined]


def test_duplicate_new_codes_are_rejected_and_a_fifth_product_can_follow(
    service: PolicyService,
) -> None:
    document = seed_policy_dict()
    document["products"].append(gold_product())
    service.publish(document, "Add GOLD", PM)
    duplicate = copy.deepcopy(document)
    duplicate["products"].append(gold_product())
    with pytest.raises(ValidationError) as caught:
        service.publish(duplicate, "dup GOLD", PM)
    assert ("GOLD", "code", "Product code must be unique") in error_set(caught.value)
    fifth = copy.deepcopy(document)
    silver = gold_product()
    silver.update(code="SILVER", name="Silver Loan")
    fifth["products"].append(silver)
    service.publish(fifth, "Add SILVER", PM)
    assert [p.code for p in service.get_active().document.products] == [  # type: ignore[attr-defined]
        "PERSONAL",
        "VEHICLE",
        "EDUCATION",
        "GOLD",
        "SILVER",
    ]
