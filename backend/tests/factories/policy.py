"""Policy row factory shared by the policy repository tests."""

import hashlib
import json
from datetime import datetime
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
