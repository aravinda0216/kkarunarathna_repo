"""EP-22, EP-23 request bodies and the ApplicationStateResult response wrapper."""

from pydantic import BaseModel, ConfigDict, Field

from src.types.enums import ApplicationState


class ApplicationStateResult(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: str
    state: ApplicationState
    loan_id: str | None


class RequestReuploadRequest(BaseModel):
    """Optional underwriter note (<= 500 characters after trimming) for the audit summary."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    comment: str | None = Field(default=None, max_length=500)


class RejectApplicationRequest(BaseModel):
    """`reason_code` must exist in the pinned policy (checked by the service)."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    reason_code: str = Field(min_length=1)
    comment: str = Field(min_length=1, max_length=1000)
