"""Opaque server-side session tokens (E2-S1 AC3, data-models.md 3.3)."""

import hashlib
import secrets
from datetime import datetime, timedelta
from typing import Any, cast

from sqlalchemy import CursorResult, func, insert, or_, select, update
from sqlalchemy.orm import Session

from src.repository.models.identity import SessionToken, User


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


class SessionTokenRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def issue(
        self,
        user_id: str,
        issued_at: datetime | None = None,
        expires_at: datetime | None = None,
    ) -> str:
        """Create a session for `user_id` and return the raw token (shown once, never stored).

        `issued_at` comes from the caller's clock; when omitted the database stamps it.
        `expires_at` is the absolute expiry; None means the token never expires.
        """
        token = secrets.token_urlsafe(32)
        self._session.execute(
            insert(SessionToken).values(
                token_hash=hash_token(token),
                user_id=user_id,
                issued_at=issued_at if issued_at is not None else func.current_timestamp(),
                expires_at=expires_at,
            )
        )
        self._session.flush()
        return token

    def resolve(
        self, token: str, now: datetime | None = None, idle_timeout: timedelta | None = None
    ) -> User | None:
        """The user a live token belongs to, or None.

        Live means unrevoked and, when `now` is given, not past `expires_at` and not idle for
        longer than `idle_timeout` (measured from the last use, else from issue). A live
        resolution with `now` records the use as `last_seen_at`.
        """
        token_hash = hash_token(token)
        query = (
            select(User)
            .join(SessionToken, SessionToken.user_id == User.id)
            .where(SessionToken.token_hash == token_hash)
            .where(SessionToken.revoked_at.is_(None))
        )
        if now is not None:
            query = query.where(
                or_(SessionToken.expires_at.is_(None), SessionToken.expires_at > now)
            )
            if idle_timeout is not None:
                last_use = func.coalesce(SessionToken.last_seen_at, SessionToken.issued_at)
                query = query.where(last_use > now - idle_timeout)
        user = self._session.scalars(query).one_or_none()
        if user is not None and now is not None:
            self._session.execute(
                update(SessionToken)
                .where(SessionToken.token_hash == token_hash)
                .values(last_seen_at=now)
            )
        return user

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
