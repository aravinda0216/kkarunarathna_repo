"""E2-S1 AC3 / F032: opaque session tokens."""

import hashlib
import re
from datetime import datetime, timedelta

import pytest
from sqlalchemy import text
from sqlalchemy.orm import Session

from src.config.settings import Settings
from src.repository.identity_seed import load_identity_seed, seed_identity
from src.repository.session_token_repository import SessionTokenRepository


@pytest.fixture
def tokens(session: Session) -> SessionTokenRepository:
    seed_identity(
        session,
        load_identity_seed(Settings().resolved_seed_dir() / "users.json"),
        datetime(2026, 12, 12, 9, 0, 0),
    )
    return SessionTokenRepository(session)


def test_issue_returns_unique_url_safe_tokens_of_at_least_32_chars(
    tokens: SessionTokenRepository,
) -> None:
    issued = [tokens.issue("u-applicant-1") for _ in range(25)]
    assert all(re.fullmatch(r"[A-Za-z0-9_-]{32,}", token) for token in issued)
    assert len(set(issued)) == len(issued)


def test_resolve_returns_the_user(tokens: SessionTokenRepository) -> None:
    applicant, admin = tokens.issue("u-applicant-1"), tokens.issue("u-admin")
    resolved = tokens.resolve(applicant)
    assert resolved is not None
    assert (resolved.id, resolved.role) == ("u-applicant-1", "APPLICANT")
    other = tokens.resolve(admin)
    assert other is not None
    assert other.id == "u-admin"


@pytest.mark.parametrize("bad", ["unknown", "", " ", "../../etc/passwd", "' OR 1=1 --"])
def test_unknown_tokens_resolve_to_none(tokens: SessionTokenRepository, bad: str) -> None:
    tokens.issue("u-admin")
    assert tokens.resolve(bad) is None


def test_tampered_tokens_resolve_to_none(tokens: SessionTokenRepository) -> None:
    token = tokens.issue("u-admin")
    assert tokens.resolve(token + "x") is None
    assert tokens.resolve(token[:-1]) is None


def test_only_the_sha256_is_stored(tokens: SessionTokenRepository, session: Session) -> None:
    token = tokens.issue("u-applicant-2", issued_at=datetime(2026, 12, 12, 10, 0, 0))
    row = session.execute(
        text("SELECT token_hash, user_id, issued_at, revoked_at FROM session_tokens")
    ).one()
    assert row[0] == hashlib.sha256(token.encode()).hexdigest()
    assert row[1] == "u-applicant-2"
    assert row[2].startswith("2026-12-12 10:00:00")
    assert row[3] is None
    assert token not in " ".join(str(c) for c in row)


def test_issued_at_defaults_to_the_database_clock(
    tokens: SessionTokenRepository, session: Session
) -> None:
    tokens.issue("u-admin")
    assert session.execute(text("SELECT issued_at FROM session_tokens")).scalar() is not None


def test_revoked_token_does_not_resolve(tokens: SessionTokenRepository, session: Session) -> None:
    revoked, live = tokens.issue("u-admin"), tokens.issue("u-admin")
    session.execute(
        text("UPDATE session_tokens SET revoked_at = '2026-12-12 11:00:00' WHERE token_hash = :h"),
        {"h": hashlib.sha256(revoked.encode()).hexdigest()},
    )
    assert tokens.resolve(revoked) is None
    assert tokens.resolve(live) is not None


def test_token_resolves_from_a_fresh_session(
    tokens: SessionTokenRepository, session: Session, engine: object
) -> None:
    token = tokens.issue("u-underwriter")
    session.commit()
    from sqlalchemy.orm import sessionmaker

    with sessionmaker(bind=engine)() as other:  # type: ignore[arg-type]
        user = SessionTokenRepository(other).resolve(token)
        assert user is not None
        assert user.id == "u-underwriter"


def test_revoke_stamps_only_the_live_token(
    tokens: SessionTokenRepository, session: Session
) -> None:
    first, second = tokens.issue("u-admin"), tokens.issue("u-admin")
    stamp = datetime(2026, 12, 12, 11, 0, 0)
    assert tokens.revoke(first, stamp) is True
    assert tokens.resolve(first) is None
    assert tokens.resolve(second) is not None
    stored = (
        session.execute(text("SELECT revoked_at FROM session_tokens WHERE revoked_at IS NOT NULL"))
        .scalars()
        .all()
    )
    assert [datetime.fromisoformat(value) for value in stored] == [stamp]


def test_revoke_is_false_for_unknown_or_already_revoked_tokens(
    tokens: SessionTokenRepository,
) -> None:
    token = tokens.issue("u-admin")
    stamp = datetime(2026, 12, 12, 11, 0, 0)
    assert tokens.revoke("unknown", stamp) is False
    assert tokens.revoke(token, stamp) is True
    assert tokens.revoke(token, datetime(2026, 12, 13)) is False


NOW = datetime(2026, 12, 12, 10, 0, 0)


def test_resolve_enforces_expiry_and_idle_timeout(tokens: SessionTokenRepository) -> None:
    token = tokens.issue("u-admin", NOW, NOW + timedelta(hours=8))
    idle = timedelta(minutes=30)
    assert tokens.resolve(token, NOW + timedelta(minutes=29), idle) is not None
    # the use at +29 min moved the idle window
    assert tokens.resolve(token, NOW + timedelta(minutes=58), idle) is not None
    assert tokens.resolve(token, NOW + timedelta(minutes=89), idle) is None
    assert tokens.resolve(token) is not None  # no clock given: no time checks


def test_resolve_rejects_a_token_past_its_expiry(tokens: SessionTokenRepository) -> None:
    token = tokens.issue("u-admin", NOW, NOW + timedelta(minutes=10))
    assert tokens.resolve(token, NOW + timedelta(minutes=10), None) is None
    assert tokens.resolve(token, NOW + timedelta(minutes=9), None) is not None
