"""Startup step 90 (E11-S1): replay the demo scenarios when SEED_DEMO_DATA is on."""

import logging

from sqlalchemy.orm import Session

from src.config.settings import Settings
from src.repository.application_repository import ApplicationRepository
from src.service.seed.scenario_models import load_scenarios
from src.service.seed.seed_runner import SeedRunner

logger = logging.getLogger(__name__)


def run(session: Session, settings: Settings) -> None:
    if not settings.seed_demo_data:
        logger.info("demo seed skipped: SEED_DEMO_DATA is off")
        return
    if ApplicationRepository(session).list():
        logger.info("demo seed skipped: the database already holds applications")
        return
    SeedRunner(session).run(load_scenarios(settings.resolved_seed_dir() / "scenarios.json"))
