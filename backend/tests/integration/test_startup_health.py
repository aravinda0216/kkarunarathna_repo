"""E11-S2 AC2: /health answers 200 within 1 s of the 'startup complete' log line."""

import logging
import time

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

pytestmark = pytest.mark.integration
HEALTH_BUDGET_SECONDS = 1.0


@pytest.fixture
def seed_on(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SEED_DEMO_DATA", "true")


def test_health_is_green_within_one_second_of_startup_complete(
    seed_on: None, app: FastAPI, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.INFO)
    with TestClient(app) as client:
        logged_at = time.perf_counter()
        messages = [r.getMessage() for r in caplog.records]
        assert any("startup complete" in m for m in messages), messages
        response = client.get("/health")
        elapsed = time.perf_counter() - logged_at
    assert response.status_code == 200
    assert elapsed < HEALTH_BUDGET_SECONDS
