"""E1-S4 AC3, AC4 / F020, F021, F022: uniform {code, message, details} error mapping."""

import asyncio
import json
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import BaseModel
from starlette.exceptions import HTTPException
from starlette.types import Receive, Scope, Send

from src.api.middleware import UnhandledErrorMiddleware
from src.types import errors as E
from tests.conftest import LogCapture

PAN, AADHAAR = "ABCDE1234F", "123456789012"
ENVELOPE_KEYS = {"code", "message", "details"}


class Body(BaseModel):
    amount: int


@pytest.fixture
def probes(app: FastAPI) -> FastAPI:
    @app.get("/__probe/{kind}")
    def probe(kind: str) -> dict[str, bool]:
        if kind == "policy":
            raise E.PolicyViolationError(["R-INC-01"])
        if kind == "notfound":
            raise E.NotFoundError(f"Application for {PAN} not found")
        if kind == "forbidden":
            raise E.ForbiddenError(f"aadhaar {AADHAAR} may not do this")
        if kind == "validation":
            raise E.ValidationError(f"bad pan {PAN.lower()}")
        if kind == "state":
            raise E.InvalidStateTransitionError(f"cannot move {PAN}")
        if kind == "append":
            raise E.AppendOnlyViolationError("audit rows are append-only")
        if kind == "teapot":
            raise HTTPException(418, "short and stout")
        if kind == "unavailable":
            raise HTTPException(503, f"down {PAN}")
        if kind == "boom":
            raise RuntimeError(f"secret {PAN} {AADHAAR} at /Users/dev/app/secret_module.py")
        return {"ok": True}

    @app.post("/__probe/body")
    def body(payload: Body) -> dict[str, bool]:
        return {"ok": payload.amount > 0}

    return app


def _envelope(response: Any, status: int, code: str, cid: str) -> dict[str, Any]:
    assert response.status_code == status, response.text
    payload = response.json()
    assert set(payload) == ENVELOPE_KEYS
    assert payload["code"] == code
    assert isinstance(payload["message"], str)
    assert payload["message"]
    assert isinstance(payload["details"], dict)
    assert response.headers["x-correlation-id"] == cid
    for raw in (PAN, PAN.lower(), AADHAAR):
        assert raw not in response.text
    return dict(payload)


@pytest.mark.parametrize(
    ("kind", "status", "code"),
    [
        ("policy", 422, "POLICY_VIOLATION"),
        ("notfound", 404, "NOT_FOUND"),
        ("forbidden", 403, "FORBIDDEN"),
        ("validation", 422, "VALIDATION_ERROR"),
        ("state", 409, "INVALID_STATE"),
    ],
)
def test_domain_errors_map_to_the_envelope(
    probes: FastAPI, client: TestClient, kind: str, status: int, code: str
) -> None:
    response = client.get(f"/__probe/{kind}", headers={"X-Correlation-ID": f"cid-{kind}"})
    payload = _envelope(response, status, code, f"cid-{kind}")
    if kind == "policy":
        assert payload["details"] == {"reason_codes": ["R-INC-01"]}


def test_domain_error_messages_are_masked_not_echoed(probes: FastAPI, client: TestClient) -> None:
    message = client.get("/__probe/notfound").json()["message"]
    assert message == "Application for XXXXX1234X not found"


def test_subclasses_of_a_mapped_error_use_the_parent_mapping(
    app: FastAPI, client: TestClient
) -> None:
    class MissingLoan(E.NotFoundError):
        pass

    @app.get("/__probe/subclass")
    def probe() -> None:
        raise MissingLoan("no such loan")

    _envelope(
        client.get("/__probe/subclass", headers={"X-Correlation-ID": "sub-1"}),
        404,
        "NOT_FOUND",
        "sub-1",
    )


@pytest.mark.parametrize(
    "body",
    [
        json.dumps({"amount": PAN, "pan": PAN, "aadhaar": AADHAAR}),
        '{"amount": ABCDE1234F',
        "",
        json.dumps({"amount": 12.5, "pan": PAN}),
        json.dumps([PAN]),
    ],
)
def test_request_validation_has_field_and_message_only(
    probes: FastAPI, client: TestClient, body: str
) -> None:
    response = client.post(
        "/__probe/body",
        content=body,
        headers={"Content-Type": "application/json", "X-Correlation-ID": "v-1"},
    )
    payload = _envelope(response, 422, "VALIDATION_ERROR", "v-1")
    errors = payload["details"]["errors"]
    assert errors
    assert all(set(e) == {"field", "message"} for e in errors)
    assert "12.5" not in response.text
    assert "ABCDE" not in response.text.upper()


def test_request_validation_names_the_field(probes: FastAPI, client: TestClient) -> None:
    response = client.post("/__probe/body", json={"amount": "x"})
    assert [e["field"] for e in response.json()["details"]["errors"]] == ["amount"]


def test_unknown_route_is_a_404_envelope_without_path_echo(client: TestClient) -> None:
    _envelope(
        client.get(f"/no/such/{PAN}", headers={"X-Correlation-ID": "nf-1"}),
        404,
        "NOT_FOUND",
        "nf-1",
    )


def test_wrong_method_is_a_405_envelope_with_allow_header(client: TestClient) -> None:
    response = client.post("/health", headers={"X-Correlation-ID": "m-1"})
    _envelope(response, 405, "VALIDATION_ERROR", "m-1")
    assert "GET" in response.headers["allow"]


def test_other_http_errors_use_generic_messages(probes: FastAPI, client: TestClient) -> None:
    teapot = _envelope(
        client.get("/__probe/teapot", headers={"X-Correlation-ID": "t-1"}),
        418,
        "VALIDATION_ERROR",
        "t-1",
    )
    assert teapot["message"] == "Request could not be processed"
    down = _envelope(
        client.get("/__probe/unavailable", headers={"X-Correlation-ID": "u-1"}),
        503,
        "INTERNAL_ERROR",
        "u-1",
    )
    assert down["message"] == "An unexpected error occurred"


def test_unhandled_exception_is_a_generic_500_with_header_and_error_log(
    probes: FastAPI, client: TestClient, logs: LogCapture
) -> None:
    response = client.get("/__probe/boom", headers={"X-Correlation-ID": "boom-1"})
    payload = _envelope(response, 500, "INTERNAL_ERROR", "boom-1")
    assert payload["details"] == {}
    for leak in ("Traceback", "RuntimeError", "secret", ".py", "/Users", "probe"):
        assert leak not in response.text
    errors = [r for r in logs.records() if r["level"] == "ERROR"]
    assert [r["correlation_id"] for r in errors] == ["boom-1"]
    assert "Traceback" not in json.dumps({k: v for k, v in errors[0].items() if k != "exception"})
    assert PAN not in json.dumps(errors)
    assert AADHAAR not in json.dumps(errors)


def test_generated_id_is_also_on_a_500(probes: FastAPI, client: TestClient) -> None:
    response = client.get("/__probe/boom")
    assert response.status_code == 500
    assert len(response.headers["x-correlation-id"]) == 36


def test_append_only_violation_is_an_internal_error(probes: FastAPI, client: TestClient) -> None:
    _envelope(
        client.get("/__probe/append", headers={"X-Correlation-ID": "ao-1"}),
        500,
        "INTERNAL_ERROR",
        "ao-1",
    )


def test_error_after_the_response_started_is_reraised_not_replaced() -> None:
    sent: list[dict[str, Any]] = []

    async def failing_app(scope: Scope, receive: Receive, send: Send) -> None:
        await send({"type": "http.response.start", "status": 200, "headers": []})
        raise RuntimeError("late failure")

    async def receive() -> dict[str, Any]:
        return {"type": "http.request"}

    async def send(message: Any) -> None:
        sent.append(message)

    with pytest.raises(RuntimeError, match="late failure"):
        asyncio.run(UnhandledErrorMiddleware(failing_app)({"type": "http"}, receive, send))
    assert [m["type"] for m in sent] == ["http.response.start"]
