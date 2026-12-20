"""Integration fixtures: the demo seed replayed on a fresh, migrated, identity+policy DB."""

from collections.abc import Callable, Iterator
from pathlib import Path

import pytest
from sqlalchemy.orm import Session, sessionmaker

from src.config.settings import Settings
from src.repository.database import create_shared_engine, init_database
from src.service.seed.scenario_models import ScenarioFile, load_scenarios
from src.service.seed.seed_runner import SeedRunner, SeedSummary
from src.service.startup import s20_identity_seed, s30_policy_seed, s40_clock_init

SEED_DIR = Path(__file__).resolve().parents[2] / "seed"
SeededDb = Callable[[], "tuple[Session, SeedSummary]"]


@pytest.fixture
def scenarios() -> ScenarioFile:
    return load_scenarios(SEED_DIR / "scenarios.json")


@pytest.fixture
def seeded_db(scenarios: ScenarioFile) -> Iterator[SeededDb]:
    """Factory: each call builds a fresh in-memory database, seeds it and returns the session."""
    settings = Settings(seed_dir=str(SEED_DIR))
    opened: list[Session] = []
    engines = []

    def build() -> tuple[Session, SeedSummary]:
        engine = create_shared_engine()
        engines.append(engine)
        init_database(engine)
        session = sessionmaker(bind=engine, expire_on_commit=False)()
        opened.append(session)
        for step in (s20_identity_seed, s30_policy_seed, s40_clock_init):
            step.run(session, settings)
        summary = SeedRunner(session).run(scenarios)
        session.commit()
        return session, summary

    yield build
    for session in opened:
        session.close()
    for engine in engines:
        engine.dispose()
