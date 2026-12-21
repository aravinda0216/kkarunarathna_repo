"""VULN-001..003: the stub sign-in only exists in demo mode, and sessions expire."""

from collections.abc import Iterator
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient

from src.api.app import create_app
from src.config.settings import Settings
from src.service.clock_service import ClockService
from tests.api.conftest import SignIn
from tests.conftest import LogCapture

ME = "/api/v1/auth/me"


@pytest.fixture
def no_stub_client(logs: LogCapture) -> Iterator[TestClient]:
    app = create_app(Settings(app_env="production", auth_mode="disabled", seed_demo_data=False))
    with TestClient(app) as client:
        yield client


def test_stub_endpoints_are_not_found_when_demo_auth_is_off(no_stub_client: TestClient) -> None:
    assert no_stub_client.get("/api/v1/auth/users").status_code == 404
    response = no_stub_client.post("/api/v1/auth/sign-in", json={"user_id": "u-admin"})
    assert response.status_code == 404
    assert no_stub_client.get("/health").status_code == 200


class _Clock:
    def __init__(self, monkeypatch: pytest.MonkeyPatch) -> None:
        self.offset = timedelta(0)
        real = ClockService.now_utc
        monkeypatch.setattr(ClockService, "now_utc", staticmethod(lambda: real() + self.offset))


@pytest.fixture
def clock(monkeypatch: pytest.MonkeyPatch) -> _Clock:
    return _Clock(monkeypatch)


def test_token_expires_after_the_absolute_ttl(
    client: TestClient, sign_in_as: SignIn, clock: _Clock
) -> None:
    headers = sign_in_as("u-admin")
    ttl = timedelta(minutes=Settings().session_ttl_minutes)
    idle = timedelta(minutes=Settings().session_idle_minutes)
    # Keep the session busy so only the absolute limit can end it.
    while clock.offset + idle < ttl:
        clock.offset += idle - timedelta(minutes=1)
        assert client.get(ME, headers=headers).status_code == 200
    clock.offset = ttl + timedelta(seconds=1)
    assert client.get(ME, headers=headers).status_code == 401


def test_token_expires_after_the_idle_timeout(
    client: TestClient, sign_in_as: SignIn, clock: _Clock
) -> None:
    headers = sign_in_as("u-admin")
    idle = timedelta(minutes=Settings().session_idle_minutes)
    clock.offset = idle - timedelta(minutes=1)
    assert client.get(ME, headers=headers).status_code == 200
    clock.offset += idle - timedelta(minutes=1)  # use refreshed the idle window
    assert client.get(ME, headers=headers).status_code == 200
    clock.offset += idle + timedelta(seconds=1)
    assert client.get(ME, headers=headers).status_code == 401
