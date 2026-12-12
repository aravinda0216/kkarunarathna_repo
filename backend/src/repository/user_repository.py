"""Read access to seeded users (E2-S1)."""

from collections.abc import Collection

from sqlalchemy import select
from sqlalchemy.orm import Session

from src.repository.models.identity import ApplicantProfile, User


class UserRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def get(self, user_id: str) -> User | None:
        return self._session.get(User, user_id)

    def list_all(self) -> list[User]:
        return list(self._session.scalars(select(User).order_by(User.id)))

    def get_profile(self, user_id: str) -> ApplicantProfile | None:
        return self._session.get(ApplicantProfile, user_id)

    def display_names(self, user_ids: Collection[str]) -> dict[str, str]:
        """display_name per existing user id; unknown ids (e.g. 'system') are absent."""
        rows = self._session.execute(
            select(User.id, User.display_name).where(User.id.in_(user_ids))
        )
        return {user_id: name for user_id, name in rows}  # noqa: C416
