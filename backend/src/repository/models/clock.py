"""business_date singleton table (data-models.md section 3.4)."""

from datetime import date, datetime

from sqlalchemy import CheckConstraint, Date, DateTime
from sqlalchemy.orm import Mapped, mapped_column

from src.repository.base import Base


class BusinessDateRow(Base):
    __tablename__ = "business_date"
    __table_args__ = (CheckConstraint("id = 1", name="ck_business_date_singleton"),)

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=False)
    business_date: Mapped[date] = mapped_column(Date)
    last_eod_business_date: Mapped[date | None] = mapped_column(Date)
    last_eod_run_at: Mapped[datetime | None] = mapped_column(DateTime)
    updated_at: Mapped[datetime] = mapped_column(DateTime)
