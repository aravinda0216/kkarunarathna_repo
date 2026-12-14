"""E2-S1 AC1 / F030: UserRepository reads (seeding is covered in test_identity_seed.py)."""

from datetime import datetime

import pytest
from sqlalchemy.orm import Session

from src.repository.models.identity import User
from src.repository.user_repository import UserRepository

NOW = datetime(2026, 12, 12, 9, 0, 0)


@pytest.fixture
def users(session: Session) -> UserRepository:
    session.add_all(
        [
            User(id="u-b", display_name="Bee", role="ADMIN", created_at=NOW),
            User(id="u-a", display_name="Ay", role="APPLICANT", created_at=NOW),
        ]
    )
    session.flush()
    return UserRepository(session)


def test_list_all_is_ordered_by_id(users: UserRepository) -> None:
    assert [u.id for u in users.list_all()] == ["u-a", "u-b"]


def test_get_returns_the_row_or_none(users: UserRepository) -> None:
    found = users.get("u-a")
    assert found is not None
    assert found.display_name == "Ay"
    assert users.get("u-zzz") is None


def test_role_check_constraint_rejects_unknown_roles(session: Session) -> None:
    from sqlalchemy.exc import IntegrityError

    session.add(User(id="u-x", display_name="X", role="GUEST", created_at=NOW))
    with pytest.raises(IntegrityError):
        session.flush()
