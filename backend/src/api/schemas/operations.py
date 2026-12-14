"""Business-date advance request body (EP-07)."""

from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

from src.service.clock_service import MAX_ADVANCE_DAYS, MIN_ADVANCE_DAYS


class AdvanceBusinessDateRequest(BaseModel):
    """`days` must be a JSON integer: floats, strings, booleans and null are refused (422)."""

    model_config = ConfigDict(extra="forbid")

    days: Annotated[int, Field(strict=True, ge=MIN_ADVANCE_DAYS, le=MAX_ADVANCE_DAYS)]
