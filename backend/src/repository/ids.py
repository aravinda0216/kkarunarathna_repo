"""Deterministic, transactional entity ids: PREFIX-NNNNNN (data-models.md section 1)."""

import re

from sqlalchemy.dialects.sqlite import insert
from sqlalchemy.orm import Session

from src.repository.models.sequence import IdSequence

_PREFIX = re.compile(r"^[A-Z]{2,4}$")


class IdSequenceRepository:
    """Allocates ids inside the caller's transaction, so a rollback releases them."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def next_id(self, prefix: str) -> str:
        if not _PREFIX.fullmatch(prefix):
            raise ValueError(f"Invalid id prefix: {prefix!r}")
        statement = (
            insert(IdSequence)
            .values(prefix=prefix, next_value=2)
            .on_conflict_do_update(
                index_elements=[IdSequence.prefix],
                set_={"next_value": IdSequence.next_value + 1},
            )
            .returning(IdSequence.next_value)
        )
        following = self._session.execute(statement).scalar_one()
        return f"{prefix}-{following - 1:06d}"
