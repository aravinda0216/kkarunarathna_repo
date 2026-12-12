"""BusinessDateView (api-contracts.schema.json)."""

from datetime import date, datetime

from pydantic import BaseModel, ConfigDict


class BusinessDateView(BaseModel):
    model_config = ConfigDict(frozen=True, from_attributes=True)

    business_date: date
    last_eod_business_date: date | None
    last_eod_run_at: datetime | None
