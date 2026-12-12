"""DocumentView and TimelineEntry (api-contracts.schema.json)."""

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from src.types.enums import ApplicationState, DocumentStatus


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
