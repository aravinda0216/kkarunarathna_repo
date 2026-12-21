"""Admin request bodies (EP-33, api-contracts.schema.json OverrideRequest)."""

from typing import Annotated

from pydantic import BaseModel, ConfigDict, StringConstraints

from src.service.admin_service import MAX_COMMENT_LENGTH, MIN_COMMENT_LENGTH

OverrideComment = Annotated[
    str,
    StringConstraints(
        strict=True,
        strip_whitespace=True,
        min_length=MIN_COMMENT_LENGTH,
        max_length=MAX_COMMENT_LENGTH,
    ),
]


class OverrideRequest(BaseModel):
    """`comment` is 10..1000 characters after trimming; `reason_code` is checked by the service
    against the application's pinned policy."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    reason_code: Annotated[str, StringConstraints(strict=True, min_length=1)]
    comment: OverrideComment
