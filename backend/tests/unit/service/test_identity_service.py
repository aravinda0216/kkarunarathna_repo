"""E2-S4: IdentityService users, sign-in, resolve, me and sign-out against the migrated DB."""

import hashlib
from datetime import datetime

import pytest
from sqlalchemy import text
from sqlalchemy.orm import Session

from src.config.settings import Settings
from src.repository.identity_seed import load_identity_seed, seed_identity
from src.service.clock_service import ClockService
from src.service.identity_service import IdentityService
from src.types.enums import Role
from src.types.errors import NotFoundError
from src.types.identity import Actor

SEED_AT = datetime(2026, 12, 12, 9, 0, 0)


@pytest.fixture
def service(session: Session) -> IdentityService:
    seed_identity(
        session, load_identity_seed(Settings().resolved_seed_dir() / "users.json"), SEED_AT
    )
    ClockService(session).initialise()
    return IdentityService(session)


def test_list_users_orders_by_role_then_id(service: IdentityService) -> None:
    page = service.list_users(limit=50, offset=0)
    assert [u.id for u in page.items] == [
        "u-applicant-1",
        "u-applicant-2",
        "u-policy-manager",
        "u-underwriter",
        "u-operations",
        "u-admin",
    ]
    assert (page.total, page.limit, page.offset) == (6, 50, 0)


@pytest.mark.parametrize(
    ("limit", "offset", "expected"),
    [
        (2, 0, ["u-applicant-1", "u-applicant-2"]),
        (2, 1, ["u-applicant-2", "u-policy-manager"]),
        (1, 5, ["u-admin"]),
        (3, 4, ["u-operations", "u-admin"]),
        (2, 6, []),
    ],
)
def test_list_users_pages(
    service: IdentityService, limit: int, offset: int, expected: list[str]
) -> None:
    page = service.list_users(limit=limit, offset=offset)
    assert [u.id for u in page.items] == expected
    assert (page.total, page.limit, page.offset) == (6, limit, offset)


def test_sign_in_issues_a_token_and_stores_only_its_hash(
    service: IdentityService, session: Session
) -> None:
    response = service.sign_in("u-underwriter")
    assert response.token_type == "Bearer"
    assert response.user.id == "u-underwriter"
    assert response.user.role is Role.UNDERWRITER
    rows = session.execute(text("SELECT token_hash, user_id, revoked_at FROM session_tokens")).all()
    assert [tuple(r) for r in rows] == [
        (hashlib.sha256(response.token.encode()).hexdigest(), "u-underwriter", None)
    ]


def test_sign_in_unknown_user_raises_not_found_and_writes_nothing(
    service: IdentityService, session: Session
) -> None:
    with pytest.raises(NotFoundError) as caught:
        service.sign_in("nobody")
    assert "nobody" not in str(caught.value)
    assert session.execute(text("SELECT count(*) FROM session_tokens")).scalar() == 0
    assert session.execute(text("SELECT count(*) FROM audit_log")).scalar() == 0


def test_staff_sign_in_is_audited_and_applicant_sign_in_is_not(
    service: IdentityService, session: Session
) -> None:
    service.sign_in("u-applicant-1")
    assert session.execute(text("SELECT count(*) FROM audit_log")).scalar() == 0
    service.sign_in("u-admin")
    rows = session.execute(
        text("SELECT action, actor_id, actor_role, entity, entity_id FROM audit_log")
    ).all()
    assert [tuple(r) for r in rows] == [("SIGNED_IN", "u-admin", "ADMIN", "session", "u-admin")]


def test_resolve_returns_the_actor_for_a_live_token(service: IdentityService) -> None:
    token = service.sign_in("u-operations").token
    assert service.resolve(token) == Actor(
        user_id="u-operations", role=Role.OPERATIONS, display_name="Meera Iyer"
    )


def test_resolve_returns_none_for_unknown_tokens(service: IdentityService) -> None:
    assert service.resolve("not-a-token") is None


def test_me_includes_a_masked_profile_for_applicants_only(service: IdentityService) -> None:
    applicant = service.resolve(service.sign_in("u-applicant-1").token)
    admin = service.resolve(service.sign_in("u-admin").token)
    assert applicant is not None
    assert admin is not None
    mine = service.me(applicant)
    assert (mine.id, mine.display_name, mine.role) == (
        "u-applicant-1",
        "Asha Verma",
        Role.APPLICANT,
    )
    assert mine.profile is not None
    assert (mine.profile.pan_masked, mine.profile.aadhaar_masked) == (
        "XXXXX0000X",
        "XXXX XXXX 0000",
    )
    assert service.me(admin).profile is None


def test_me_for_an_applicant_without_a_profile(service: IdentityService, session: Session) -> None:
    actor = Actor(user_id="u-applicant-2", role=Role.APPLICANT, display_name="Rohan Mehta")
    session.execute(text("DELETE FROM applicant_profiles WHERE user_id = 'u-applicant-2'"))
    assert service.me(actor).profile is None


def test_sign_out_revokes_only_the_presented_token(
    service: IdentityService, session: Session
) -> None:
    first, second = service.sign_in("u-admin").token, service.sign_in("u-admin").token
    assert service.sign_out(first) is True
    assert service.resolve(first) is None
    assert service.resolve(second) is not None
    revoked = (
        session.execute(text("SELECT token_hash FROM session_tokens WHERE revoked_at IS NOT NULL"))
        .scalars()
        .all()
    )
    assert revoked == [hashlib.sha256(first.encode()).hexdigest()]


def test_sign_out_twice_or_with_an_unknown_token_revokes_nothing(
    service: IdentityService,
) -> None:
    token = service.sign_in("u-admin").token
    assert service.sign_out(token) is True
    assert service.sign_out(token) is False
    assert service.sign_out("not-a-token") is False
