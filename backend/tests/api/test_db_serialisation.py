"""Requests share one in-memory sqlite3 connection, so they must never use it concurrently
(SIGSEGV under parallel load) and waiting must not exhaust the threadpool (deadlock)."""

import logging
import time
from collections.abc import Iterator

import anyio
import anyio.to_thread
import httpx
from fastapi import FastAPI
from sqlalchemy.orm import Session

from src.repository import database
from tests.conftest import LogCapture

THREAD_TOKENS = 3
CONCURRENT_REQUESTS = 4 * THREAD_TOKENS
DEADLINE_SECONDS = 15
PATH = "/api/v1/auth/users"


class _SessionTracker:
    def __init__(self) -> None:
        self.active = 0
        self.peak = 0

    def get_session(self) -> Iterator[Session]:
        self.active += 1
        self.peak = max(self.peak, self.active)
        try:
            time.sleep(0.02)  # widen the window in which an overlapping request would show
            yield from database.get_session()
        finally:
            self.active -= 1


async def _fire_concurrently(app: FastAPI) -> list[int]:
    statuses: list[int] = []
    async with app.router.lifespan_context(app):
        anyio.to_thread.current_default_thread_limiter().total_tokens = THREAD_TOKENS
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:

            async def one() -> None:
                statuses.append((await client.get(PATH)).status_code)

            with anyio.fail_after(DEADLINE_SECONDS):
                async with anyio.create_task_group() as group:
                    for _ in range(CONCURRENT_REQUESTS):
                        group.start_soon(one)
    return statuses


def _run(app: FastAPI) -> list[int]:
    root = logging.getLogger()
    handlers, level = list(root.handlers), root.level
    try:
        return anyio.run(_fire_concurrently, app)
    finally:
        root.handlers[:] = handlers
        root.setLevel(level)


def test_more_concurrent_requests_than_threads_all_complete(app: FastAPI, logs: LogCapture) -> None:
    statuses = _run(app)
    assert statuses == [200] * CONCURRENT_REQUESTS


def test_request_sessions_never_overlap(app: FastAPI, logs: LogCapture) -> None:
    tracker = _SessionTracker()
    app.dependency_overrides[database.get_session] = tracker.get_session
    statuses = _run(app)
    assert statuses == [200] * CONCURRENT_REQUESTS
    assert tracker.peak == 1, f"{tracker.peak} request sessions were open at the same time"
