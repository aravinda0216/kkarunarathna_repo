"""EP-02..EP-05 test helpers shared by the auth API test modules."""

from typing import Final

import httpx

ENVELOPE: Final = {"code", "message", "details"}


def assert_unauthenticated(response: httpx.Response) -> None:
    """A 401 in the standard error envelope, with a correlation id and no details."""
    assert response.status_code == 401
    body = response.json()
    assert set(body) == ENVELOPE
    assert body["code"] == "UNAUTHENTICATED"
    assert body["message"]
    assert body["details"] == {}
    assert response.headers["x-correlation-id"]
