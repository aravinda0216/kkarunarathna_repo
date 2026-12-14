"""Application read models and the intake command (api-contracts.schema.json)."""

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from src.types.enums import ApplicationState, DecisionOutcome, DocumentStatus, Role
from src.types.identifiers import SensitiveId
from src.types.money import Money, Rate
from src.types.underwriting import BureauFlags


class DocumentView(BaseModel):
    model_config = ConfigDict(frozen=True, from_attributes=True)

    id: str
    application_id: str
    document_type: str
    label: str
    position: int = Field(ge=1)
    status: DocumentStatus
    filename: str | None
    content_type: Literal["application/pdf", "image/jpeg", "image/png"] | None
    size_bytes: int | None = Field(ge=1, le=10485760)
    uploaded_at: datetime | None
    rejection_reason: str | None
    reviewed_by: str | None
    reviewed_at: datetime | None


class TimelineEntry(BaseModel):
    model_config = ConfigDict(frozen=True, from_attributes=True)

    from_state: ApplicationState | None
    to_state: ApplicationState
    business_date: date
    changed_at: datetime


class SubmitApplicationCommand(BaseModel):
    """Validated intake input (api-contracts EP-15 body). PAN and Aadhaar are never stored raw."""

    model_config = ConfigDict(frozen=True, hide_input_in_errors=True)

    product_code: str
    amount: Money
    tenure_months: int = Field(ge=1, le=600)
    declared_monthly_income: Money
    date_of_birth: date
    pan: SensitiveId
    aadhaar: SensitiveId

    def __repr__(self) -> str:
        return f"SubmitApplicationCommand(product_code={self.product_code!r})"

    __str__ = __repr__


class ReasonCodeView(BaseModel):
    model_config = ConfigDict(frozen=True)

    code: str
    customer_message: str
    internal_description: str | None


class DecisionView(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: str
    outcome: DecisionOutcome
    reason_codes: list[ReasonCodeView] = Field(min_length=1)
    customer_messages: list[str]
    policy_version: int
    decided_by: str
    decided_by_role: Role | None
    comment: str | None
    decided_at: datetime
    business_date: date


class DocumentCounts(BaseModel):
    model_config = ConfigDict(frozen=True)

    pending: int = Field(ge=0)
    uploaded: int = Field(ge=0)
    verified: int = Field(ge=0)
    rejected: int = Field(ge=0)
    total: int = Field(ge=0)


class OverrideView(BaseModel):
    model_config = ConfigDict(frozen=True, from_attributes=True)

    id: str
    application_id: str
    admin_id: str
    original_outcome: Literal["AUTO_REJECT"]
    reason_code: str
    comment: str
    policy_version: int
    created_at: datetime


class OverrideResult(BaseModel):
    """EP-33 response: the application after an AUTO_REJECT override."""

    model_config = ConfigDict(frozen=True)

    id: str
    state: ApplicationState
    override: OverrideView


class ApplicationSummary(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: str
    applicant_id: str
    applicant_name: str
    product_code: str
    product_name: str
    amount: Money
    tenure_months: int
    state: ApplicationState
    policy_version: int
    latest_outcome: DecisionOutcome
    score: int | None = Field(ge=300, le=900)
    document_counts: DocumentCounts
    submitted_at: datetime
    updated_at: datetime


class ApplicationDetail(ApplicationSummary):
    annual_rate: Rate
    declared_monthly_income: Money
    date_of_birth: date
    pan_masked: str
    aadhaar_masked: str
    submitted_business_date: date
    bureau_flags: BureauFlags | None
    decision: DecisionView
    decisions: list[DecisionView]
    documents: list[DocumentView]
    timeline: list[TimelineEntry]
    loan_id: str | None
    override: OverrideView | None
