"""BusinessDateView (api-contracts.schema.json)."""

from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, field_serializer


class BusinessDateView(BaseModel):
    model_config = ConfigDict(frozen=True, from_attributes=True)

    business_date: date
    last_eod_business_date: date | None
    last_eod_run_at: datetime | None

    @field_serializer("last_eod_run_at", when_used="json")
    def _utc_timestamp(self, value: datetime | None) -> str | None:
        """ISO-8601 UTC with a trailing Z (api-contracts 1.2); stored values are naive UTC."""
        return None if value is None else value.isoformat() + "Z"
