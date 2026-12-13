"""Policy row factory shared by the policy repository tests."""

import copy
import hashlib
import json
from datetime import datetime
from pathlib import Path
from typing import Any

from src.repository.models.policy import PolicyVersionRow

EMPTY_DOCUMENT: dict[str, Any] = {"schema_version": 1, "products": [], "reason_codes": []}


def policy_row(version: int, status: str, **overrides: Any) -> PolicyVersionRow:
    canonical = json.dumps(EMPTY_DOCUMENT, sort_keys=True, separators=(",", ":"))
    values: dict[str, Any] = {
        "version": version,
        "status": status,
        "schema_version": 1,
        "document": dict(EMPTY_DOCUMENT),
        "document_sha256": hashlib.sha256(canonical.encode()).hexdigest(),
        "published_by": "u-policy-manager",
        "published_at": datetime(2026, 12, 12, 10, 0, 0),
        "change_note": "probe",
        "source": "EDITOR",
    }
    values.update(overrides)
    return PolicyVersionRow(**values)


_SEED_FILE = Path(__file__).resolve().parents[2] / "seed" / "policy-v1.json"


def seed_policy_dict() -> dict[str, Any]:
    """A fresh copy of the v1 seed policy document as plain JSON."""
    loaded: dict[str, Any] = json.loads(_SEED_FILE.read_text(encoding="utf-8"))
    return copy.deepcopy(loaded)


def edited_policy(**product_changes: Any) -> dict[str, Any]:
    """The seed policy with `product_changes` applied to its first product."""
    document = seed_policy_dict()
    document["products"][0].update(product_changes)
    return document
