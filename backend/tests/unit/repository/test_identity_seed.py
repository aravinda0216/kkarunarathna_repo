"""E2-S1 AC1, AC2, AC4 / F030, F031, F033: seeded users, applicant profiles and PII-safe text."""

import json
import logging
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

import pytest
from pydantic import ValidationError
from sqlalchemy import text
from sqlalchemy.orm import Session

from src.config.logging_config import configure_logging
from src.config.settings import Settings
from src.repository.identity_seed import load_identity_seed, seed_identity
from src.repository.models.identity import ApplicantProfile, User
from src.repository.user_repository import UserRepository
from src.service.startup import s20_identity_seed
from src.types.views.identity_views import ApplicantProfileView, UserView

STAMP = datetime(2026, 12, 12, 9, 0, 0)
SEED_FILE = Settings().resolved_seed_dir() / "users.json"


@pytest.fixture
def seeded(session: Session) -> Session:
    seed_identity(session, load_identity_seed(SEED_FILE), STAMP)
    return session


def test_exactly_six_seeded_users_with_stable_ids(seeded: Session) -> None:
    users = UserRepository(seeded).list_all()
    assert [(u.id, u.display_name, u.role) for u in users] == [
        ("u-admin", "Arjun Kapoor", "ADMIN"),
        ("u-applicant-1", "Asha Verma", "APPLICANT"),
        ("u-applicant-2", "Rohan Mehta", "APPLICANT"),
        ("u-operations", "Meera Iyer", "OPERATIONS"),
        ("u-policy-manager", "Priya Nair", "POLICY_MANAGER"),
        ("u-underwriter", "Vikram Rao", "UNDERWRITER"),
    ]
    assert all(u.created_at == STAMP for u in users)
    assert seeded.get(User, "system") is None


def test_each_applicant_has_a_decimal_income_profile(seeded: Session) -> None:
    repository = UserRepository(seeded)
    first, second = repository.get_profile("u-applicant-1"), repository.get_profile("u-applicant-2")
    assert first is not None
    assert second is not None
    assert (first.full_name, first.date_of_birth) == ("Asha Verma", date(1991, 4, 12))
    assert (second.full_name, second.date_of_birth) == ("Rohan Mehta", date(1996, 9, 3))
    assert first.declared_monthly_income == Decimal("85000.00")
    assert second.declared_monthly_income == Decimal("52000.00")
    assert isinstance(first.declared_monthly_income, Decimal)
    assert repository.get_profile("u-admin") is None
    assert seeded.execute(text("SELECT COUNT(*) FROM applicant_profiles")).scalar() == 2


def test_get_and_display_names(seeded: Session) -> None:
    repository = UserRepository(seeded)
    assert repository.get("u-admin") is not None
    assert repository.get("nobody") is None
    assert repository.display_names({"u-admin", "system", "u-underwriter"}) == {
        "u-admin": "Arjun Kapoor",
        "u-underwriter": "Vikram Rao",
    }


def test_views_expose_masked_values_only(seeded: Session) -> None:
    profile = UserRepository(seeded).get_profile("u-applicant-1")
    assert profile is not None
    view = ApplicantProfileView.model_validate(profile)
    assert view.pan_masked == "XXXXX0000X"
    assert view.aadhaar_masked == "XXXX XXXX 0000"
    assert set(view.model_dump()) == {
        "full_name",
        "date_of_birth",
        "declared_monthly_income",
        "pan_masked",
        "aadhaar_masked",
    }
    user = UserView.model_validate(UserRepository(seeded).get("u-admin"))
    assert (user.id, user.display_name, user.role.value) == ("u-admin", "Arjun Kapoor", "ADMIN")


def test_every_text_form_of_a_profile_is_masked(seeded: Session) -> None:
    profile = UserRepository(seeded).get_profile("u-applicant-2")
    assert profile is not None
    forms = [
        str(profile),
        repr(profile),
        f"{profile}",
        f"{profile}",
        format(profile),
        str([profile]),
    ]  # noqa: UP031
    for form in forms:
        assert "TRLPA0001K" not in form
        assert "800000000001" not in form
        assert "XXXXX0001X" in form
        assert "XXXX XXXX 0001" in form


def test_text_forms_never_raise_on_malformed_values() -> None:
    profile = ApplicantProfile(
        user_id="u-x",
        full_name="X",
        date_of_birth=date(2000, 1, 1),
        pan="bad",
        aadhaar="1",
        declared_monthly_income=Decimal("1.00"),
    )
    assert "XXXXXXXXXX" in repr(profile)
    assert "XXXX XXXX XXXX" in str(profile)


def test_profile_never_reaches_logs_in_clear(
    seeded: Session, capsys: pytest.CaptureFixture[str]
) -> None:
    root = logging.getLogger()
    handlers, level = list(root.handlers), root.level
    configure_logging(Settings())
    try:
        profile = UserRepository(seeded).get_profile("u-applicant-1")
        assert profile is not None
        logging.getLogger("tests.profile").warning(
            "profile %s / %r", profile, profile, extra={"profile": profile, "pan": "TRLPA0000K"}
        )
        logging.getLogger("tests.profile").warning("raw pan TRLPA0000K aadhaar 800000000000")
    finally:
        root.handlers[:] = handlers
        root.setLevel(level)
    out = capsys.readouterr().out
    records = [json.loads(line) for line in out.splitlines() if line.strip()]
    assert len(records) == 2
    assert "TRLPA0000K" not in out
    assert "800000000000" not in out
    assert "XXXXX0000X" in out


def test_seed_file_is_validated(tmp_path: Path) -> None:
    bad = {
        "users": [],
        "applicant_profiles": [
            {
                "user_id": "u",
                "full_name": "n",
                "date_of_birth": "2000-01-01",
                "pan": "abc",
                "aadhaar": "1",
                "declared_monthly_income": "1.00",
            }
        ],
    }
    path = tmp_path / "users.json"
    path.write_text(json.dumps(bad), encoding="utf-8")
    with pytest.raises(ValidationError):
        load_identity_seed(path)


def test_startup_step_seeds_from_the_configured_directory(session: Session, tmp_path: Path) -> None:
    (tmp_path / "users.json").write_text(
        json.dumps(
            {
                "users": [{"id": "u-only", "display_name": "Only One", "role": "ADMIN"}],
                "applicant_profiles": [],
            }
        ),
        encoding="utf-8",
    )
    s20_identity_seed.run(session, Settings(seed_dir=str(tmp_path)))
    assert [u.id for u in UserRepository(session).list_all()] == ["u-only"]
    assert UserRepository(session).get("u-only") is not None


def test_startup_step_uses_the_default_seed_directory(session: Session) -> None:
    s20_identity_seed.run(session, Settings())
    assert len(UserRepository(session).list_all()) == 6
