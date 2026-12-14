"""Startup step 40 (E2-S3): initialise the business date to the real current date."""

from sqlalchemy.orm import Session

from src.config.settings import Settings
from src.service.clock_service import ClockService


def run(session: Session, settings: Settings) -> None:
    ClockService(session).initialise()
