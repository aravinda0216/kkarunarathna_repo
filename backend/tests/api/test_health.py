"""E1-S4 AC1 / F016, F017: GET /health, CORS and the dependency helpers."""

import time
from typing import Annotated

from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session

from src.api.dependencies import get_session, page_params
from src.types.pagination import PageParams


def test_health_returns_ok_json(client: TestClient) -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
    assert response.headers["content-type"].startswith("application/json")


def test_health_answers_within_a_second(client: TestClient) -> None:
    started = time.perf_counter()
    assert client.get("/health").status_code == 200
    assert time.perf_counter() - started < 1.0


def test_health_ignores_the_query_string(client: TestClient) -> None:
    response = client.get("/health", params={"pan": "ABCDE1234F", "aadhaar": "123456789012"})
    assert response.json() == {"status": "ok"}
    assert "ABCDE" not in response.text


def test_cors_allows_the_angular_origin_only(client: TestClient) -> None:
    preflight = client.options(
        "/health",
        headers={
            "Origin": "http://localhost:4200",
            "Access-Control-Request-Method": "GET",
            "Access-Control-Request-Headers": "authorization,x-correlation-id,content-type",
        },
    )
    assert preflight.status_code == 200
    assert preflight.headers["access-control-allow-origin"] == "http://localhost:4200"
    allowed = preflight.headers["access-control-allow-headers"].lower()
    assert all(h in allowed for h in ("authorization", "x-correlation-id", "content-type"))
    assert "x-correlation-id" in preflight.headers
    simple = client.get("/health", headers={"Origin": "http://localhost:4200"})
    assert simple.headers["access-control-allow-origin"] == "http://localhost:4200"
    assert "x-correlation-id" in simple.headers["access-control-expose-headers"].lower()
    evil = client.options(
        "/health", headers={"Origin": "http://evil.example", "Access-Control-Request-Method": "GET"}
    )
    assert "access-control-allow-origin" not in evil.headers
    assert "x-correlation-id" in evil.headers


def test_page_params_dependency_validates_bounds(app: FastAPI) -> None:
    @app.get("/__probe/page")
    def page(params: Annotated[PageParams, Depends(page_params)]) -> dict[str, int]:
        return {"limit": params.limit, "offset": params.offset}

    with TestClient(app) as probe:
        assert probe.get("/__probe/page").json() == {"limit": 50, "offset": 0}
        assert probe.get("/__probe/page?limit=200&offset=3").json() == {"limit": 200, "offset": 3}
        assert probe.get("/__probe/page?limit=201").status_code == 422
        assert probe.get("/__probe/page?limit=0").status_code == 422
        assert probe.get("/__probe/page?offset=-1").status_code == 422


def test_get_session_dependency_yields_a_working_session(app: FastAPI) -> None:
    @app.get("/__probe/session")
    def probe_session(db: Annotated[Session, Depends(get_session)]) -> dict[str, int]:
        return {"users": len(db.execute(text("SELECT id FROM users")).all())}

    with TestClient(app) as probe:
        assert probe.get("/__probe/session").json() == {"users": 6}
