"""E3-S2 AC1 / F059: policy v1 is seeded from policy-v1.json with the BRD 11.2 values."""

import hashlib
import json
from datetime import datetime
from decimal import Decimal
from pathlib import Path

import pytest
from sqlalchemy import text
from sqlalchemy.orm import Session

from src.config.settings import Settings
from src.repository.policy_seed import (
    SEED_CHANGE_NOTE,
    PolicySeedError,
    canonical_json,
    seed_policy_v1,
)
from src.repository.policy_version_repository import PolicyVersionRepository
from src.service.startup import s30_policy_seed
from src.types.policy_document import PolicyDocument

SEED_FILE = Settings().resolved_seed_dir() / "policy-v1.json"
PUBLISHED = datetime(2026, 12, 12, 9, 0, 0)


@pytest.fixture
def seeded(session: Session) -> Session:
    seed_policy_v1(session, SEED_FILE, PUBLISHED)
    session.commit()
    return session


def test_version_1_is_active_system_seed(seeded: Session) -> None:
    row = PolicyVersionRepository(seeded).get_active()
    assert (row.version, row.status, row.schema_version) == (1, "ACTIVE", 1)
    assert (row.published_by, row.source, row.change_note) == ("system", "SEED", SEED_CHANGE_NOTE)
    assert row.published_at == PUBLISHED


def test_snapshot_has_the_exact_brd_values(seeded: Session) -> None:
    document = PolicyDocument.model_validate(PolicyVersionRepository(seeded).get_active().document)
    products = {p.code: p for p in document.products}
    assert set(products) == {"PERSONAL", "VEHICLE", "EDUCATION"}
    personal = products["PERSONAL"]
    assert (personal.min_monthly_income, personal.annual_rate) == (
        Decimal("25000.00"),
        Decimal("13.50"),
    )
    assert (personal.auto_approve_score, personal.auto_reject_score) == (750, 600)
    assert len(document.reason_codes) == 11


def test_stored_document_is_canonical_with_a_matching_hash(seeded: Session) -> None:
    stored, sha = seeded.execute(
        text("SELECT document, document_sha256 FROM policy_versions")
    ).one()
    document = json.loads(stored)
    assert list(document) == sorted(document)
    assert (
        sha
        == hashlib.sha256(
            json.dumps(document, sort_keys=True, separators=(",", ":")).encode()
        ).hexdigest()
    )
    parsed = PolicyDocument.model_validate(document)
    assert canonical_json(parsed) == json.dumps(document, sort_keys=True, separators=(",", ":"))


def test_seed_file_matches_the_test_fixture() -> None:
    fixture = Path(__file__).resolve().parents[2] / "fixtures" / "policy_v1.json"
    assert PolicyDocument.model_validate_json(
        SEED_FILE.read_text()
    ) == PolicyDocument.model_validate_json(fixture.read_text())


def test_invalid_seed_file_is_rejected(session: Session, tmp_path: Path) -> None:
    document = json.loads(SEED_FILE.read_text())
    document["products"][0]["min_age"] = document["products"][0]["max_age"]
    bad = tmp_path / "policy-v1.json"
    bad.write_text(json.dumps(document), encoding="utf-8")
    with pytest.raises(PolicySeedError, match="policy-v1.json is invalid"):
        seed_policy_v1(session, bad, PUBLISHED)


def test_startup_step_seeds_v1_and_applies_pending_migrations(session: Session) -> None:
    s30_policy_seed.run(session, Settings())
    assert [r.version for r in PolicyVersionRepository(session).list_all()] == [1]
    assert PolicyVersionRepository(session).get_active().source == "SEED"
