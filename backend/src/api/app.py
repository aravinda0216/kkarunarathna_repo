"""FastAPI application factory (E1-S4): lifespan(bootstrap), middleware, handlers, routers."""

import importlib
import pkgutil
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import APIRouter, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from src.api import routers
from src.api.error_handlers import register_error_handlers
from src.api.middleware import CORRELATION_HEADER, CorrelationIdMiddleware, UnhandledErrorMiddleware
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
    register_error_handlers(app)
    for router in discover_routers():
        app.include_router(router)
    # add_middleware stacks outward: the last one added is the outermost.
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
