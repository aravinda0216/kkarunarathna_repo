"""Startup step 10 (E1-S3): bring the database to the Alembic head revision."""

from typing import cast

from sqlalchemy import Engine
from sqlalchemy.orm import Session

from src.config.settings import Settings
from src.repository.database import init_database


def run(session: Session, settings: Settings) -> None:
    init_database(cast(Engine, session.get_bind()))
