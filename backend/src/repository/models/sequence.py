"""id_sequences table (data-models.md section 3.5)."""

from sqlalchemy import CheckConstraint, Text
from sqlalchemy.orm import Mapped, mapped_column

from src.repository.base import Base


class IdSequence(Base):
    __tablename__ = "id_sequences"
    __table_args__ = (CheckConstraint("next_value >= 1", name="ck_id_sequences_next_value"),)

    prefix: Mapped[str] = mapped_column(Text, primary_key=True)
    next_value: Mapped[int]
