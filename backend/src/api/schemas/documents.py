"""EP-18..EP-20 request body and response wrapper (api-contracts.schema.json)."""

from typing import Self

from pydantic import BaseModel, ConfigDict, Field

from src.types.enums import ApplicationState
from src.types.views.application_views import DocumentView


class DocumentActionResult(DocumentView):
    """The document after an upload or review, plus the application's resulting state."""

    application_state: ApplicationState

    @classmethod
    def of(cls, document: DocumentView, application_state: ApplicationState) -> Self:
        return cls(**dict(document), application_state=application_state)


class RejectDocumentRequest(BaseModel):
    """`reason` is 1..500 characters after trimming."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    reason: str = Field(min_length=1, max_length=500)
