"""FastAPI application factory (E1-S4): lifespan(bootstrap), middleware, handlers, routers."""

import copy
import importlib
import pkgutil
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import APIRouter, FastAPI
from fastapi._body_limit import wrap_app_with_body_limit
from fastapi.middleware.cors import CORSMiddleware
from fastapi.routing import APIRoute, request_response

from src.api import routers
from src.api.error_handlers import register_error_handlers
from src.api.middleware import (
    CORRELATION_HEADER,
    CorrelationIdMiddleware,
    SerialisedRequestsMiddleware,
    UnhandledErrorMiddleware,
)
from src.config.settings import Settings
from src.repository import database
from src.service import bootstrap

_ALLOWED_METHODS = ["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"]
_ALLOWED_HEADERS = ["Authorization", CORRELATION_HEADER, "Content-Type"]


def discover_routers() -> list[APIRouter]:
    """Every `router` exposed by a module of src.api.routers, in module-name order."""
    found: list[APIRouter] = []
    for info in sorted(pkgutil.iter_modules(routers.__path__), key=lambda i: i.name):
        module = importlib.import_module(f"{routers.__name__}.{info.name}")
        found.append(module.router)
    return found


def _bind_to_app(route: APIRoute, app: FastAPI) -> APIRoute:
    """A per-app copy of `route` whose handler resolves `app.dependency_overrides`.

    The handler captures its `dependency_overrides_provider` when the route is built, and a
    route built by a standalone APIRouter has none. Copying (not mutating) keeps the module-level
    routers reusable by every app that `create_app` builds.
    """
    bound = copy.copy(route)
    bound.dependency_overrides_provider = app
    bound.app = wrap_app_with_body_limit(
        request_response(bound.get_route_handler()), bound.max_body_size
    )
    return bound


def create_app(settings: Settings | None = None) -> FastAPI:
    """Build the application. Importing this module performs no startup work."""
    config = settings or Settings()

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        bootstrap.startup(config)
        try:
            yield
        finally:
            database.engine.dispose()

    app = FastAPI(title="TrueLend", lifespan=lifespan)
    app.state.settings = config
    register_error_handlers(app)
    for router in discover_routers():
        # Mounted route by route (not via include_router, which wraps the whole router in one
        # opaque entry) so that `app.routes` lists every path operation with its path/methods.
        for route in router.routes:
            app.router.routes.append(
                _bind_to_app(route, app) if isinstance(route, APIRoute) else route
            )
    # add_middleware stacks outward: the last one added is the outermost.
    app.add_middleware(SerialisedRequestsMiddleware)
    app.add_middleware(UnhandledErrorMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=config.cors_origins,
        allow_methods=_ALLOWED_METHODS,
        allow_headers=_ALLOWED_HEADERS,
        expose_headers=[CORRELATION_HEADER],
    )
    app.add_middleware(CorrelationIdMiddleware)
    return app
