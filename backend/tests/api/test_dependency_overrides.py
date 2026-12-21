"""`app.dependency_overrides` must apply to every mounted route (route registration)."""

from collections.abc import Callable, Iterator
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.dependencies.models import Dependant
from fastapi.dependencies.utils import get_dependant
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient

from src.api import dependencies as deps
from src.api.app import create_app
from src.types.enums import Role
from src.types.identity import Actor


class _Hit(Exception):
    """Raised by a recording override so the request stops right there."""


def _calls(dependant: Dependant) -> Iterator[Callable[..., Any]]:
    for sub in dependant.dependencies:
        if sub.call is not None:
            yield sub.call
        yield from _calls(sub)


def _dependant_of(call: Callable[..., Any]) -> Dependant:
    return get_dependant(path="/", call=call)


def _route_dependency_pairs() -> list[tuple[str, str, Callable[..., Any]]]:
    pairs: list[tuple[str, str, Callable[..., Any]]] = []
    for route in create_app().routes:
        if not isinstance(route, APIRoute):
            continue
        method = sorted(route.methods or ())[0]
        for call in dict.fromkeys(_calls(route.dependant)):
            pairs.append((method, route.path, call))
    return pairs


_PAIRS = _route_dependency_pairs()


def _fake_actor() -> Actor:
    return Actor(user_id="u-fake", role=Role.ADMIN, display_name="Fake")


def test_every_route_uses_the_app_as_dependency_overrides_provider(app: FastAPI) -> None:
    api_routes = [r for r in app.routes if isinstance(r, APIRoute)]
    assert api_routes
    assert all(r.dependency_overrides_provider is app for r in api_routes)


def test_routes_are_not_shared_between_apps() -> None:
    first, second = create_app(), create_app()
    for a, b in zip(first.routes, second.routes, strict=True):
        if isinstance(a, APIRoute) and isinstance(b, APIRoute):
            assert a.dependency_overrides_provider is first
            assert b.dependency_overrides_provider is second


def test_openapi_lists_every_route_path(app: FastAPI) -> None:
    paths = {r.path for r in app.routes if isinstance(r, APIRoute)}
    assert paths <= set(app.openapi()["paths"])


def test_overriding_current_actor_lets_a_protected_route_succeed_without_a_header(
    app: FastAPI, client: TestClient
) -> None:
    assert client.get("/api/v1/auth/me").status_code == 401
    app.dependency_overrides[deps.current_actor] = _fake_actor
    response = client.get("/api/v1/auth/me")
    assert response.status_code == 200
    assert "u-fake" in response.text


def test_overriding_get_clock_service_is_called(app: FastAPI, client: TestClient) -> None:
    called: list[bool] = []

    def recording_clock() -> Any:
        called.append(True)
        raise _Hit

    app.dependency_overrides[deps.get_clock_service] = recording_clock
    app.dependency_overrides[deps.current_actor] = _fake_actor
    assert client.get("/api/v1/business-date").status_code == 500
    assert called


@pytest.mark.parametrize(
    ("method", "path", "dependency"),
    _PAIRS,
    ids=[f"{m} {p} {getattr(d, '__name__', repr(d))}" for m, p, d in _PAIRS],
)
def test_override_of_any_route_dependency_takes_effect(
    app: FastAPI,
    client: TestClient,
    method: str,
    path: str,
    dependency: Callable[..., Any],
) -> None:
    called: list[bool] = []

    def recording_override() -> Any:
        called.append(True)
        raise _Hit

    # Let the request get past authentication unless the dependency under test is part of it.
    if dependency not in {deps.current_actor, *_calls(_dependant_of(deps.current_actor))}:
        app.dependency_overrides[deps.current_actor] = _fake_actor
    app.dependency_overrides[dependency] = recording_override
    client.request(method, path, headers={"Authorization": "Bearer x"})
    assert called
