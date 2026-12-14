"""PolicyVersionSummary / PolicyVersionDetail (api-contracts.schema.json)."""

from datetime import datetime
from typing import Self

from pydantic import BaseModel, ConfigDict

from src.types.enums import PolicySource, PolicyStatus
from src.types.policy_document import PolicyDocument


class PolicyVersionSummary(BaseModel):
    model_config = ConfigDict(frozen=True)

    version: int
    status: PolicyStatus
    published_by: str
    published_by_name: str | None
    published_at: datetime
    change_note: str
    source: PolicySource


class PolicyVersionDetail(BaseModel):
    """A version summary plus its full policy document snapshot (contract: allOf).

    The contract declares this view by composition (`allOf: [PolicyVersionSummary, {document}]`),
    so it declares no fields of its own: build it with `PolicyVersionDetail.of(summary, document)`
    and the summary fields and `document` are carried as validated extras that serialise
    exactly as the contract's flattened object.
    """

    model_config = ConfigDict(frozen=True, extra="allow")

    @classmethod
    def of(cls, summary: PolicyVersionSummary, document: PolicyDocument) -> Self:
        return cls(**dict(summary), document=document)
