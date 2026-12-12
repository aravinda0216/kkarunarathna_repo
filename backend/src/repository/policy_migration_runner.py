"""Policy document migrations: numbered files that publish a new version (E3-S2 AC4).

A migration module `pNNNN_<name>.py` exposes FROM_SCHEMA, TO_SCHEMA and
`upgrade(doc: dict) -> dict`. Applying one publishes the result as version N+1 with
source POLICY_MIGRATION; version N's snapshot is never rewritten.
"""

import copy
import importlib.util
import re
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

from sqlalchemy.orm import Session

from src.repository.policy_seed import SYSTEM_ACTOR, build_version_row
from src.repository.policy_version_repository import PolicyVersionRepository
from src.types.enums import PolicySource, PolicyStatus
from src.types.policy_document import PolicyDocument

DEFAULT_MIGRATIONS_DIR = Path(__file__).resolve().parents[2] / "migrations" / "policy"
_MIGRATION_FILE = re.compile(r"^p\d{4}_\w+\.py$")


class PolicyMigrationError(ValueError):
    """A policy migration produced a document that does not match its declared schema."""


@dataclass(frozen=True)
class PolicyMigration:
    name: str
    from_schema: int
    to_schema: int
    upgrade: Callable[[dict[str, Any]], dict[str, Any]]


def discover_migrations(directory: Path) -> list[PolicyMigration]:
    """Migrations in filename order. Files are loaded by path, never via sys.path."""
    found: list[PolicyMigration] = []
    for path in sorted(directory.iterdir()):
        if not _MIGRATION_FILE.match(path.name):
            continue
        spec = importlib.util.spec_from_file_location(f"policy_migration_{path.stem}", path)
        assert spec is not None
        assert spec.loader is not None
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        found.append(
            PolicyMigration(path.stem, module.FROM_SCHEMA, module.TO_SCHEMA, module.upgrade)
        )
    return found


def apply_pending(
    session: Session, published_at: datetime, directory: Path = DEFAULT_MIGRATIONS_DIR
) -> list[int]:
    """Apply every migration whose FROM_SCHEMA matches the ACTIVE snapshot, in order.

    Returns the version numbers published. Migrations for other schema versions are skipped.
    """
    repository = PolicyVersionRepository(session)
    published: list[int] = []
    for migration in discover_migrations(directory):
        active = repository.get_active()
        if active.schema_version != migration.from_schema:
            continue
        upgraded = PolicyDocument.model_validate(migration.upgrade(copy.deepcopy(active.document)))
        if upgraded.schema_version != migration.to_schema:
            raise PolicyMigrationError(
                f"{migration.name} must produce schema_version {migration.to_schema}, "
                f"got {upgraded.schema_version}"
            )
        version = max(row.version for row in repository.list_all()) + 1
        repository.supersede_active_and_add(
            build_version_row(
                upgraded,
                version=version,
                status=PolicyStatus.ACTIVE,
                published_by=SYSTEM_ACTOR,
                published_at=published_at,
                change_note=f"Policy migration {migration.name}: schema "
                f"{migration.from_schema} to {migration.to_schema}",
                source=PolicySource.POLICY_MIGRATION,
            )
        )
        published.append(version)
    return published
