"""Example policy migration used by the runner tests: schema 1 -> 2, marks A-OK-01."""

import copy
from typing import Any

FROM_SCHEMA = 1
TO_SCHEMA = 2


def upgrade(doc: dict[str, Any]) -> dict[str, Any]:
    upgraded = copy.deepcopy(doc)
    upgraded["schema_version"] = TO_SCHEMA
    for reason in upgraded["reason_codes"]:
        if reason["code"] == "A-OK-01":
            reason["internal_description"] += " [p0001]"
    return upgraded
