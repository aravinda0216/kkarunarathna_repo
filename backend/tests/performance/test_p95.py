"""E11-S3 AC5 (SM-06): p95 latency over 200 requests across five read endpoints is < 500 ms.

Runs in-process against the demo-seeded application (SEED_DEMO_DATA=true). Marked
`performance`; CI runs it in the integration job (`-m "integration or performance"`).
"""

import math
import time
from collections.abc import Callable

import pytest
from fastapi.testclient import TestClient

from tests.api.conftest import SignIn

pytestmark = pytest.mark.performance
BUDGET_SECONDS = 0.5
REQUESTS_PER_ENDPOINT = 40  # 5 endpoints x 40 = 200 requests


def p95(samples: list[float]) -> float:
    """Nearest-rank 95th percentile."""
    ordered = sorted(samples)
    return ordered[math.ceil(0.95 * len(ordered)) - 1]


def measure(call: Callable[[], int], count: int) -> list[float]:
    durations: list[float] = []
    for _ in range(count):
        started = time.perf_counter()
        status = call()
        durations.append(time.perf_counter() - started)
        assert status == 200
    return durations


@pytest.fixture(autouse=True)
def _seed_on(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SEED_DEMO_DATA", "true")


def test_p95_is_below_500ms_across_200_requests(client: TestClient, sign_in_as: SignIn) -> None:
    admin, underwriter = sign_in_as("u-admin"), sign_in_as("u-underwriter")
    operations = sign_in_as("u-operations")
    loans = client.get("/api/v1/loans", headers=operations, params={"limit": 50})
    assert loans.status_code == 200, loans.text
    items = loans.json()["items"]
    assert items, "demo seed produced no loans"
    loan_path = f"/api/v1/loans/{items[0]['id']}"

    def get(path: str, headers: dict[str, str]) -> Callable[[], int]:
        return lambda: client.get(path, headers=headers).status_code

    endpoints = {
        "catalogue": get("/api/v1/catalogue", admin),
        "application list": get("/api/v1/admin/applications", admin),
        "queue": get("/api/v1/underwriting/queue", underwriter),
        "loan detail": get(loan_path, operations),
        "portfolio": get("/api/v1/admin/portfolio", admin),
    }
    everything: list[float] = []
    report: dict[str, float] = {}
    for name, call in endpoints.items():
        samples = measure(call, REQUESTS_PER_ENDPOINT)
        everything += samples
        report[name] = p95(samples)
    assert len(everything) == 200
    per_endpoint = {name: round(value * 1000, 1) for name, value in report.items()}
    summary = f"overall p95={p95(everything) * 1000:.1f} ms; per endpoint (ms)={per_endpoint}"
    assert p95(everything) < BUDGET_SECONDS, summary
    assert max(report.values()) < BUDGET_SECONDS, summary


def test_p95_helper_uses_nearest_rank() -> None:
    assert p95([float(n) for n in range(1, 101)]) == 95.0
    assert p95([1.0]) == 1.0
    assert p95([0.1] * 19 + [9.0]) == 0.1
