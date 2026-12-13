"""Opaque server-side session tokens (E2-S1 AC3, data-models.md 3.3)."""

import hashlib
import secrets
from datetime import datetime
from typing import Any, cast

from sqlalchemy import CursorResult, func, insert, select, update
from sqlalchemy.orm import Session

from src.repository.models.identity import SessionToken, User


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


class SessionTokenRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def issue(self, user_id: str, issued_at: datetime | None = None) -> str:
        """Create a session for `user_id` and return the raw token (shown once, never stored).

        `issued_at` comes from the caller's clock; when omitted the database stamps it.
        """
        token = secrets.token_urlsafe(32)
        self._session.execute(
            insert(SessionToken).values(
                token_hash=hash_token(token),
                user_id=user_id,
                issued_at=issued_at if issued_at is not None else func.current_timestamp(),
            )
        )
        self._session.flush()
        return token

    def resolve(self, token: str) -> User | None:
        """The user a live (unrevoked) token belongs to, or None."""
        return self._session.scalars(
            select(User)
            .join(SessionToken, SessionToken.user_id == User.id)
            .where(SessionToken.token_hash == hash_token(token))
            .where(SessionToken.revoked_at.is_(None))
        ).one_or_none()

    def revoke(self, token: str, revoked_at: datetime) -> bool:
        """Revoke exactly this live token; False when it is unknown or already revoked.

        `revoked_at` is the only column that ever changes on a session row (data-models 3.3).
        """
        statement = (
            update(SessionToken)
            .where(SessionToken.token_hash == hash_token(token))
            .where(SessionToken.revoked_at.is_(None))
            .values(revoked_at=revoked_at)
        )
        result = cast("CursorResult[Any]", self._session.execute(statement))
        self._session.flush()
        return bool(result.rowcount)
