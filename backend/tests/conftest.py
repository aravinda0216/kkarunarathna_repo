"""Shared pytest fixtures: a fresh, fully migrated in-memory database per test."""

import io
import json
import logging
import sys
from collections.abc import Iterator
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import Engine
from sqlalchemy.orm import Session, sessionmaker

from src.api.app import create_app
from src.repository.database import create_shared_engine, init_database


@pytest.fixture(autouse=True)
def _demo_seed_off(monkeypatch: pytest.MonkeyPatch) -> None:
    """Tests start without the demo seed (deployment.md); integration tests turn it on."""
    monkeypatch.setenv("SEED_DEMO_DATA", "false")


@pytest.fixture
def engine() -> Iterator[Engine]:
    """Fresh shared-connection engine migrated to head through init_database."""
    fresh = create_shared_engine()
    init_database(fresh)
    yield fresh
    fresh.dispose()


@pytest.fixture
def session(engine: Engine) -> Iterator[Session]:
    with sessionmaker(bind=engine, expire_on_commit=False)() as db_session:
        yield db_session


@pytest.fixture
def app() -> FastAPI:
    """A fresh application; add probe routes to it before entering `client`."""
    return create_app()


class LogCapture:
    """The JSON log lines written by the root handler installed during app startup."""

    def __init__(self) -> None:
        self.stream = io.StringIO()

    def records(self) -> list[dict[str, Any]]:
        lines = [line for line in self.stream.getvalue().splitlines() if line.strip()]
        return [json.loads(line) for line in lines]

    def text(self) -> str:
        return self.stream.getvalue()


@pytest.fixture
def logs(monkeypatch: pytest.MonkeyPatch) -> LogCapture:
    """Redirects stdout before startup so the JSON handler writes into `logs`."""
    capture = LogCapture()
    monkeypatch.setattr(sys, "stdout", capture.stream)
    return capture


@pytest.fixture
def client(app: FastAPI, logs: LogCapture) -> Iterator[TestClient]:
    """TestClient running the real lifespan (migrations + seeds) on the shared engine.

    Startup reinstalls the root JSON handler (bound to `logs`), so the previous logging
    configuration is restored afterwards. Leaving the block disposes the shared engine,
    which wipes the in-memory database for the next test.
    """
    root = logging.getLogger()
    handlers, level = list(root.handlers), root.level
    with TestClient(app) as test_client:
        yield test_client
    root.handlers[:] = handlers
    root.setLevel(level)
