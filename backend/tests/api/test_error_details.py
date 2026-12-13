"""E2-S4 envelope prelude: ForbiddenError.required_roles / ValidationError.errors in details."""

from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from src.types import errors as E

PAN, AADHAAR = "ABCDE1234F", "123456789012"
ERRORS: list[dict[str, Any]] = [
    {"product_code": "PERSONAL", "field": "min_age", "message": "Minimum age must be below max"},
    {"product_code": None, "field": "reason_codes", "message": f"pan {PAN} aadhaar {AADHAAR}"},
]


@pytest.fixture
def probes(app: FastAPI) -> FastAPI:
    @app.get("/__probe/{kind}")
    def probe(kind: str) -> dict[str, bool]:
        if kind == "forbidden-roles":
            raise E.ForbiddenError("nope", required_roles=["ADMIN", "OPERATIONS"])
        if kind == "forbidden-plain":
            raise E.ForbiddenError("nope")
        if kind == "forbidden-none":
            raise E.ForbiddenError()
        if kind == "validation-errors":
            raise E.ValidationError("Policy document is invalid", errors=ERRORS)
        if kind == "validation-plain":
            raise E.ValidationError("bad value")
        if kind == "validation-none":
            raise E.ValidationError()
        return {"ok": True}

    return app


def test_forbidden_error_defaults_to_no_required_roles() -> None:
    assert E.ForbiddenError().required_roles == []
    assert E.ForbiddenError("x").required_roles == []
    assert E.ForbiddenError("x", required_roles=("ADMIN",)).required_roles == ["ADMIN"]


def test_validation_error_defaults_to_no_errors() -> None:
    assert E.ValidationError().errors == []
    assert E.ValidationError("y").errors == []
    assert E.ValidationError("y", errors=ERRORS).errors == ERRORS


def test_errors_are_copied_not_aliased() -> None:
    roles = ["ADMIN"]
    forbidden = E.ForbiddenError(required_roles=roles)
    roles.append("OPERATIONS")
    assert forbidden.required_roles == ["ADMIN"]
    errors = list(ERRORS)
    validation = E.ValidationError(errors=errors)
    errors.clear()
    assert validation.errors == ERRORS


def test_forbidden_roles_reach_details(probes: FastAPI) -> None:
    with TestClient(probes) as client:
        response = client.get("/__probe/forbidden-roles", headers={"X-Correlation-ID": "cid-f1"})
    assert response.status_code == 403
    body = response.json()
    assert body["code"] == "FORBIDDEN"
    assert body["details"] == {"required_roles": ["ADMIN", "OPERATIONS"]}
    assert set(body) == {"code", "message", "details"}
    assert response.headers["x-correlation-id"] == "cid-f1"


@pytest.mark.parametrize("kind", ["forbidden-plain", "forbidden-none"])
def test_forbidden_without_roles_keeps_empty_details(probes: FastAPI, kind: str) -> None:
    with TestClient(probes) as client:
        response = client.get(f"/__probe/{kind}")
    assert response.status_code == 403
    assert response.json()["details"] == {}


def test_validation_errors_reach_details_redacted(probes: FastAPI) -> None:
    with TestClient(probes) as client:
        response = client.get("/__probe/validation-errors")
    assert response.status_code == 422
    body = response.json()
    assert body["code"] == "VALIDATION_ERROR"
    assert set(body["details"]) == {"errors"}
    first, second = body["details"]["errors"]
    assert first == ERRORS[0]
    assert set(second) == {"product_code", "field", "message"}
    assert second["product_code"] is None
    assert second["field"] == "reason_codes"
    for raw in (PAN, PAN.lower(), AADHAAR):
        assert raw not in response.text
    assert "XXXXX1234X" in second["message"]
    assert "XXXX XXXX 9012" in second["message"]


@pytest.mark.parametrize("kind", ["validation-plain", "validation-none"])
def test_validation_without_errors_keeps_empty_details(probes: FastAPI, kind: str) -> None:
    with TestClient(probes) as client:
        response = client.get(f"/__probe/{kind}")
    assert response.status_code == 422
    assert response.json()["details"] == {}


def test_error_entries_may_be_models(app: FastAPI) -> None:
    from src.types.policy_validation import PolicyValidationError

    entry = PolicyValidationError(product_code="PERSONAL", field="min_age", message="bad")

    @app.get("/__probe-model")
    def probe_model() -> dict[str, bool]:
        raise E.ValidationError("invalid", errors=[entry])

    with TestClient(app) as client:
        response = client.get("/__probe-model")
    assert response.json()["details"] == {
        "errors": [{"product_code": "PERSONAL", "field": "min_age", "message": "bad"}]
    }
