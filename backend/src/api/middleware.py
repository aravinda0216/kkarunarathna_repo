"""Pure-ASGI middleware: correlation ids, access log, CORS-safe 500 mapping.

Pure ASGI (not BaseHTTPMiddleware) so the correlation id contextvar reaches sync route
handlers and so every response, including 500s and CORS preflights, carries the header.
"""

import asyncio
import logging
import re
import time
import uuid
import weakref
from typing import Any

from starlette.types import ASGIApp, Message, Receive, Scope, Send

from src.api.error_handlers import internal_error_response
from src.config.context import correlation_id_var

CORRELATION_HEADER = "X-Correlation-ID"
_HEADER_BYTES = CORRELATION_HEADER.lower().encode("latin-1")
_VALID_ID = re.compile(r"[A-Za-z0-9_.-]{1,128}")
_UNMATCHED = "<unmatched>"

access_logger = logging.getLogger("src.api.access")
error_logger = logging.getLogger("src.api.errors")


def resolve_correlation_id(scope: Scope) -> str:
    """The caller's X-Correlation-ID when valid (1..128 of [A-Za-z0-9-_.]), else a new UUID4."""
    for name, value in scope["headers"]:
        if name == _HEADER_BYTES:
            candidate: str = value.decode("latin-1")
            if _VALID_ID.fullmatch(candidate):
                return candidate
            break
    return str(uuid.uuid4())


class CorrelationIdMiddleware:
    """Binds the correlation id for the request, echoes it, and writes the access log.

    The access record carries method, route template, status and duration only: never the
    raw path or query string, which can hold PAN/Aadhaar (system-design 3.3).
    """

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        correlation_id = resolve_correlation_id(scope)
        token = correlation_id_var.set(correlation_id)
        started = time.perf_counter()
        status = 500

        async def send_with_header(message: Message) -> None:
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
                headers = [(k, v) for k, v in message["headers"] if k.lower() != _HEADER_BYTES]
                headers.append((_HEADER_BYTES, correlation_id.encode("latin-1")))
                message = {**message, "headers": headers}
            await send(message)

        try:
            await self.app(scope, receive, send_with_header)
        finally:
            route: Any = scope.get("route")
            access_logger.info(
                "request completed",
                extra={
                    "method": scope["method"],
                    "path": getattr(route, "path", _UNMATCHED),
                    "status": status,
                    "duration_ms": round((time.perf_counter() - started) * 1000, 2),
                },
            )
            correlation_id_var.reset(token)


class UnhandledErrorMiddleware:
    """Turns any exception that escaped the routes into a logged, generic 500 envelope.

    Sits inside CORS and the correlation middleware, so the 500 keeps both sets of headers
    (ServerErrorMiddleware would re-raise and lose them).
    """

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        response_started = False

        async def tracking_send(message: Message) -> None:
            nonlocal response_started
            if message["type"] == "http.response.start":
                response_started = True
            await send(message)

        try:
            await self.app(scope, receive, tracking_send)
        except Exception:
            error_logger.exception("unhandled exception")
            if response_started:
                raise
            await internal_error_response()(scope, receive, send)


class SerialisedRequestsMiddleware:
    """Runs HTTP requests one at a time: they all share a single sqlite3 connection.

    Two worker threads using that connection at once crash the interpreter (SIGSEGV). The
    wait happens on the event loop, never in a threadpool thread, so queued requests cannot
    exhaust the thread limiter and starve the request that holds the lock. One lock per event
    loop, because an asyncio.Lock must not be shared across loops (each TestClient has one).

    The lock is also held while the request body is read (a slow client can stall other
    requests). Reading the body first would mean buffering it ahead of the per-route size
    limits (which run inside the app) and replaying it through a synthetic `receive`, with
    its own disconnect and memory edge cases. That is not worth the risk for a local,
    single-process, in-memory demo; request bodies are small and the upload route is capped
    at 10 MiB by `max_body_size`. Revisit when the database no longer needs serialisation.
    """

    def __init__(self, app: ASGIApp) -> None:
        self.app = app
        self._locks: weakref.WeakKeyDictionary[asyncio.AbstractEventLoop, asyncio.Lock] = (
            weakref.WeakKeyDictionary()
        )

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        loop = asyncio.get_running_loop()
        lock = self._locks.setdefault(loop, asyncio.Lock())
        async with lock:
            await self.app(scope, receive, send)
