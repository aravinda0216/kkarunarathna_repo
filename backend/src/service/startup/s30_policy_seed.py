"""Startup step 30 (E3-S2): seed policy v1, then apply pending policy migrations."""

from sqlalchemy.orm import Session

from src.config.settings import Settings
from src.repository.policy_migration_runner import apply_pending
from src.repository.policy_seed import seed_policy_v1
from src.service.clock_service import ClockService


def run(session: Session, settings: Settings) -> None:
    published_at = ClockService.now_utc()
    seed_policy_v1(session, settings.resolved_seed_dir() / "policy-v1.json", published_at)
    apply_pending(session, published_at)
