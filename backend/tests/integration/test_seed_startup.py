"""E11-S1: the real application lifespan seeds the demo data end to end, within budget."""

import time

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import text

from src.repository.database import SessionLocal
from src.service.seed.scenario_models import ScenarioFile

pytestmark = pytest.mark.integration
STARTUP_BUDGET_SECONDS = 10.0  # design target is 3 s; the margin absorbs a loaded CI runner


@pytest.fixture
def seed_on(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SEED_DEMO_DATA", "true")


def test_startup_with_seeding_serves_the_seeded_data(
    seed_on: None, app: FastAPI, scenarios: ScenarioFile
) -> None:
    started = time.perf_counter()
    with TestClient(app) as client:
        elapsed = time.perf_counter() - started
        assert client.get("/health").status_code == 200
        with SessionLocal() as session:
            apps = session.execute(text("SELECT COUNT(*) FROM applications")).scalar()
            loans = session.execute(text("SELECT COUNT(DISTINCT bucket) FROM loans")).scalar()
            eod = session.execute(
                text("SELECT business_date = last_eod_business_date FROM business_date")
            ).scalar()
    assert apps == len(scenarios.applications)
    assert loans == 5
    assert eod == 1
    assert elapsed < STARTUP_BUDGET_SECONDS


def test_startup_without_seeding_leaves_the_database_empty(app: FastAPI) -> None:
    with TestClient(app), SessionLocal() as session:
        assert session.execute(text("SELECT COUNT(*) FROM applications")).scalar() == 0
