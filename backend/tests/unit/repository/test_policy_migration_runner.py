"""E3-S2 AC4 / F062: policy migrations publish new versions and never rewrite old ones."""

import shutil
from datetime import datetime
from pathlib import Path

import pytest
from sqlalchemy import text
from sqlalchemy.orm import Session

from src.config.settings import Settings
from src.repository.policy_migration_runner import (
    DEFAULT_MIGRATIONS_DIR,
    PolicyMigrationError,
    apply_pending,
    discover_migrations,
)
from src.repository.policy_seed import seed_policy_v1
from src.repository.policy_version_repository import PolicyVersionRepository

FIXTURES = Path(__file__).resolve().parents[2] / "fixtures" / "policy_migrations"
PUBLISHED = datetime(2026, 12, 12, 9, 0, 0)

SECOND = """
import copy
FROM_SCHEMA = 2
TO_SCHEMA = 3
def upgrade(doc):
    doc = copy.deepcopy(doc)
    doc["schema_version"] = 3
    for reason in doc["reason_codes"]:
        if reason["code"] == "A-OK-01":
            reason["internal_description"] += " [p0002]"
    return doc
"""
NEVER = """
FROM_SCHEMA = 7
TO_SCHEMA = 8
def upgrade(doc):
    raise AssertionError("must never run")
"""
WRONG_TARGET = """
FROM_SCHEMA = 1
TO_SCHEMA = 5
def upgrade(doc):
    doc["schema_version"] = 2
    return doc
"""


@pytest.fixture
def seeded(session: Session) -> Session:
    seed_policy_v1(session, Settings().resolved_seed_dir() / "policy-v1.json", PUBLISHED)
    session.commit()
    return session


def _directory(tmp_path: Path, **extra: str) -> Path:
    shutil.copy(FIXTURES / "p0001_example.py", tmp_path / "p0001_example.py")
    for name, body in extra.items():
        (tmp_path / name).write_text(body, encoding="utf-8")
    (tmp_path / "README.md").write_text("ignored", encoding="utf-8")
    (tmp_path / "__init__.py").write_text("", encoding="utf-8")
    return tmp_path


def test_shipped_directory_has_no_migrations_for_v1() -> None:
    assert discover_migrations(DEFAULT_MIGRATIONS_DIR) == []


def test_discovery_orders_by_filename_and_ignores_other_files(tmp_path: Path) -> None:
    directory = _directory(tmp_path, **{"p0002_second.py": SECOND})
    assert [m.name for m in discover_migrations(directory)] == ["p0001_example", "p0002_second"]


def test_chained_migrations_publish_versions_and_keep_v1_byte_identical(
    seeded: Session, tmp_path: Path
) -> None:
    directory = _directory(tmp_path, **{"p0002_second.py": SECOND, "p0009_never.py": NEVER})
    before = seeded.execute(text("SELECT document, document_sha256 FROM policy_versions")).one()
    published = apply_pending(seeded, PUBLISHED, directory)
    seeded.commit()
    assert published == [2, 3]
    rows = PolicyVersionRepository(seeded).list_all()
    assert [(r.version, r.status, r.schema_version, r.source) for r in rows] == [
        (1, "SUPERSEDED", 1, "SEED"),
        (2, "SUPERSEDED", 2, "POLICY_MIGRATION"),
        (3, "ACTIVE", 3, "POLICY_MIGRATION"),
    ]
    assert all(r.published_by == "system" and r.change_note for r in rows)
    after = seeded.execute(
        text("SELECT document, document_sha256 FROM policy_versions WHERE version=1")
    ).one()
    assert tuple(after) == tuple(before)
    descriptions = [
        next(
            rc["internal_description"]
            for rc in r.document["reason_codes"]
            if rc["code"] == "A-OK-01"
        )
        for r in rows
    ]
    assert descriptions[1] == descriptions[0] + " [p0001]"
    assert descriptions[2] == descriptions[0] + " [p0001] [p0002]"


def test_nothing_pending_publishes_nothing(seeded: Session, tmp_path: Path) -> None:
    assert apply_pending(seeded, PUBLISHED, tmp_path) == []
    assert [r.version for r in PolicyVersionRepository(seeded).list_all()] == [1]


def test_migration_must_reach_its_declared_schema(seeded: Session, tmp_path: Path) -> None:
    (tmp_path / "p0001_wrong.py").write_text(WRONG_TARGET, encoding="utf-8")
    with pytest.raises(PolicyMigrationError, match="p0001_wrong must produce schema_version 5"):
        apply_pending(seeded, PUBLISHED, tmp_path)
