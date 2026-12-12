"""Startup step 20 (E2-S1): seed users and applicant profiles from users.json."""

from sqlalchemy.orm import Session

from src.config.settings import Settings
from src.repository.identity_seed import load_identity_seed, seed_identity
from src.service.clock_service import ClockService


def run(session: Session, settings: Settings) -> None:
    seed = load_identity_seed(settings.resolved_seed_dir() / "users.json")
    seed_identity(session, seed, ClockService.now_utc())
