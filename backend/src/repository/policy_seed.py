"""Policy snapshot construction and the v1 seed loader (E3-S2 AC1, data-models 4.1)."""

import hashlib
import json
from datetime import datetime
from pathlib import Path
from typing import Any

from sqlalchemy.orm import Session

from src.repository.models.policy import PolicyVersionRow
from src.repository.policy_version_repository import PolicyVersionRepository
from src.types.enums import PolicySource, PolicyStatus
from src.types.policy_document import PolicyDocument
from src.types.policy_validation import validate_policy

SYSTEM_ACTOR = "system"
SEED_CHANGE_NOTE = "Initial policy loaded from policy-v1.json"


class PolicySeedError(ValueError):
    """The seed policy file violates the BR-19 rules."""


def canonical_json(document: PolicyDocument) -> str:
    """Sorted-key, compact JSON with money and rates as 2-dp strings."""
    return json.dumps(document.model_dump(mode="json"), sort_keys=True, separators=(",", ":"))


def build_version_row(
    document: PolicyDocument,
    *,
    version: int,
    status: PolicyStatus,
    published_by: str,
    published_at: datetime,
    change_note: str,
    source: PolicySource,
) -> PolicyVersionRow:
    """A PolicyVersionRow holding the canonical snapshot and its SHA-256."""
    canonical = canonical_json(document)
    snapshot: dict[str, Any] = json.loads(canonical)
    return PolicyVersionRow(
        version=version,
        status=status.value,
        schema_version=document.schema_version,
        document=snapshot,
        document_sha256=hashlib.sha256(canonical.encode("utf-8")).hexdigest(),
        published_by=published_by,
        published_at=published_at,
        change_note=change_note,
        source=source.value,
    )


def seed_policy_v1(session: Session, seed_file: Path, published_at: datetime) -> PolicyVersionRow:
    """Load policy-v1.json as version 1, ACTIVE, published by 'system'."""
    document = PolicyDocument.model_validate_json(seed_file.read_text(encoding="utf-8"))
    errors = validate_policy(document)
    if errors:
        raise PolicySeedError(f"{seed_file.name} is invalid: {[e.message for e in errors]}")
    row = build_version_row(
        document,
        version=1,
        status=PolicyStatus.ACTIVE,
        published_by=SYSTEM_ACTOR,
        published_at=published_at,
        change_note=SEED_CHANGE_NOTE,
        source=PolicySource.SEED,
    )
    return PolicyVersionRepository(session).add(row)
