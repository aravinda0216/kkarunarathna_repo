"""Users, sign-in, token resolution, sign-out and the current profile (E2-S4)."""

from datetime import timedelta

from sqlalchemy.orm import Session

from src.config.settings import Settings
from src.repository.models.identity import User
from src.repository.session_token_repository import SessionTokenRepository
from src.repository.user_repository import UserRepository
from src.service.audit_service import AuditService
from src.service.clock_service import ClockService
from src.types.enums import AuditAction, Role
from src.types.errors import NotFoundError
from src.types.identity import Actor
from src.types.pagination import Page
from src.types.views.identity_views import ApplicantProfileView, MeView, SignInResponse, UserView

_ROLE_ORDER = {role: position for position, role in enumerate(Role)}
_SESSION_ENTITY = "session"
_TOKEN_TYPE = "Bearer"


class IdentityService:
    def __init__(self, session: Session, settings: Settings | None = None) -> None:
        self._settings = settings or Settings()
        self._users = UserRepository(session)
        self._tokens = SessionTokenRepository(session)
        self._clock = ClockService(session)
        self._audit = AuditService(session)

    def list_users(self, limit: int, offset: int) -> Page[UserView]:
        """Seeded users, applicants first and then by role order, one page."""
        users = sorted(self._users.list_all(), key=lambda u: (_ROLE_ORDER[Role(u.role)], u.id))
        window = users[offset : offset + limit]
        return Page[UserView](
            items=[UserView.model_validate(user) for user in window],
            total=len(users),
            limit=limit,
            offset=offset,
        )

    def sign_in(self, user_id: str) -> SignInResponse:
        """Issue a token for a seeded user; staff sign-ins are audited (EP-03)."""
        user = self._users.get(user_id)
        if user is None:
            raise NotFoundError("User not found")
        now = self._clock.now_utc()
        expires_at = now + timedelta(minutes=self._settings.session_ttl_minutes)
        token = self._tokens.issue(user.id, now, expires_at)
        if Role(user.role) is not Role.APPLICANT:
            self._audit.record(
                user.id,
                user.role,
                AuditAction.SIGNED_IN,
                _SESSION_ENTITY,
                user.id,
                f"{user.display_name} signed in",
                None,
            )
        return SignInResponse(
            token=token, token_type=_TOKEN_TYPE, user=UserView.model_validate(user)
        )

    def resolve(self, token: str) -> Actor | None:
        """The actor a live token belongs to, or None for unknown, revoked or expired tokens.

        A token expires `session_ttl_minutes` after sign-in and after `session_idle_minutes`
        without use; every successful resolution counts as use.
        """
        idle = timedelta(minutes=self._settings.session_idle_minutes)
        user = self._tokens.resolve(token, self._clock.now_utc(), idle)
        return None if user is None else _actor_of(user)

    def me(self, actor: Actor) -> MeView:
        """The actor's identity; only applicants carry a (masked) profile."""
        profile = None
        if actor.role is Role.APPLICANT:
            row = self._users.get_profile(actor.user_id)
            profile = None if row is None else ApplicantProfileView.model_validate(row)
        return MeView(
            id=actor.user_id, display_name=actor.display_name, role=actor.role, profile=profile
        )

    def sign_out(self, token: str) -> bool:
        """Revoke exactly this token; other sessions of the same user stay valid."""
        return self._tokens.revoke(token, self._clock.now_utc())


def _actor_of(user: User) -> Actor:
    return Actor(user_id=user.id, role=Role(user.role), display_name=user.display_name)
