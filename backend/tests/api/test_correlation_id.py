"""E1-S4 AC2 / F018, F019: X-Correlation-ID echo, generation, validation and log binding."""

import json
import logging
import uuid

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from src.config.context import get_correlation_id
from tests.conftest import LogCapture


def _is_uuid4(value: str) -> bool:
    parsed = uuid.UUID(value)
    return parsed.version == 4 and str(parsed) == value


@pytest.mark.parametrize("supplied", ["probe-echo-1", "x", "a" * 128, "A.b_c-9"])
def test_valid_supplied_id_is_echoed(client: TestClient, supplied: str) -> None:
    assert (
        client.get("/health", headers={"X-Correlation-ID": supplied}).headers["x-correlation-id"]
        == supplied
    )


def test_header_name_is_case_insensitive(client: TestClient) -> None:
    assert (
        client.get("/health", headers={"x-correlation-id": "lc-1"}).headers["x-correlation-id"]
        == "lc-1"
    )


def test_uuid4_is_generated_when_absent(client: TestClient) -> None:
    first = client.get("/health").headers["x-correlation-id"]
    second = client.get("/health").headers["x-correlation-id"]
    assert _is_uuid4(first)
    assert _is_uuid4(second)
    assert first != second


@pytest.mark.parametrize("bad", ["a" * 129, "has space", "a/b", "<script>", "semi;colon", ""])
def test_invalid_supplied_id_is_replaced(client: TestClient, bad: str) -> None:
    value = client.get("/health", headers={"X-Correlation-ID": bad}).headers["x-correlation-id"]
    assert _is_uuid4(value)
    assert value != bad


def test_duplicate_headers_use_the_first_value(client: TestClient) -> None:
    response = client.get(
        "/health", headers=[("X-Correlation-ID", "first-1"), ("X-Correlation-ID", "second-2")]
    )
    assert response.headers["x-correlation-id"] == "first-1"


def test_id_reaches_sync_handlers_and_logs(
    app: FastAPI, client: TestClient, logs: LogCapture
) -> None:
    seen: list[str | None] = []

    @app.get("/__probe/cid")
    def probe() -> dict[str, bool]:
        seen.append(get_correlation_id())
        logging.getLogger("tests.probe").warning("inside handler")
        return {"ok": True}

    client.get("/__probe/cid", headers={"X-Correlation-ID": "probe-cid-1"})
    assert seen == ["probe-cid-1"]
    inside = [r for r in logs.records() if r["message"] == "inside handler"]
    assert [r["correlation_id"] for r in inside] == ["probe-cid-1"]
    assert get_correlation_id() is None


def test_access_log_records_template_status_and_duration_only(
    app: FastAPI, client: TestClient, logs: LogCapture
) -> None:
    @app.get("/__probe/items/{item_id}")
    def item(item_id: str) -> dict[str, str]:
        return {"id": item_id}

    client.get(
        "/__probe/items/ABCDE1234F?pan=ABCDE1234F&aadhaar=123456789012",
        headers={"X-Correlation-ID": "acc-1"},
    )
    client.get("/missing/ABCDE1234F", headers={"X-Correlation-ID": "acc-2"})
    out = json.dumps([r for r in logs.records() if r["logger"] != "httpx"])
    records = {r["correlation_id"]: r for r in logs.records() if r["logger"] == "src.api.access"}
    assert records["acc-1"]["method"] == "GET"
    assert records["acc-1"]["path"] == "/__probe/items/{item_id}"
    assert records["acc-1"]["status"] == 200
    assert records["acc-1"]["duration_ms"] >= 0
    assert records["acc-2"]["path"] == "<unmatched>"
    assert records["acc-2"]["status"] == 404
    assert "ABCDE1234F" not in out
    assert "123456789012" not in out
    assert "pan=" not in out
