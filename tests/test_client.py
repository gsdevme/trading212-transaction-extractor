"""Tests for the Trading212 HTTP client using an httpx mock transport."""

from __future__ import annotations

import httpx
import pytest

from trading212_extractor.api.client import ApiError, AuthError, Trading212Client
from trading212_extractor.api.ratelimit import RateLimiter


class _Clock:
    def __init__(self) -> None:
        self.now = 0.0

    def time(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.now += seconds


def _limiter() -> RateLimiter:
    clock = _Clock()
    return RateLimiter(min_interval=10.0, clock=clock.time, sleeper=clock.sleep)


def _client(handler: httpx.MockTransport, api_key: str = "test-key") -> Trading212Client:
    return Trading212Client(
        "https://live.trading212.com",
        api_key,
        rate_limiter=_limiter(),
        transport=handler,
    )


def test_get_sends_raw_authorization_header_and_returns_json() -> None:
    seen: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request.headers["authorization"])
        return httpx.Response(200, json={"items": [], "nextPagePath": None})

    with _client(httpx.MockTransport(handler), api_key="raw-key-123") as client:
        body = client.get("/api/v0/equity/history/orders?limit=50")

    assert body == {"items": [], "nextPagePath": None}
    # Legacy scheme: the key is sent verbatim, no "Bearer "/"Basic " prefix.
    assert seen == ["raw-key-123"]


def test_get_retries_after_429_then_succeeds() -> None:
    calls = {"n": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        if calls["n"] == 1:
            return httpx.Response(429, headers={"retry-after": "30"}, text="slow down")
        return httpx.Response(200, json={"items": [], "nextPagePath": None})

    with _client(httpx.MockTransport(handler)) as client:
        body = client.get("/api/v0/equity/history/orders")

    assert calls["n"] == 2
    assert body["items"] == []


def test_get_raises_auth_error_on_401() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(401, text="bad key")

    with _client(httpx.MockTransport(handler)) as client, pytest.raises(AuthError):
        client.get("/api/v0/equity/history/orders")


def test_get_raises_api_error_on_500() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(500, text="boom")

    with _client(httpx.MockTransport(handler)) as client, pytest.raises(ApiError):
        client.get("/api/v0/equity/history/orders")


def test_get_gives_up_after_persistent_429() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(429, headers={"retry-after": "1"}, text="nope")

    client = Trading212Client(
        "https://live.trading212.com",
        "k",
        rate_limiter=_limiter(),
        transport=httpx.MockTransport(handler),
        max_retries=2,
    )
    with client, pytest.raises(ApiError, match="rate limited"):
        client.get("/api/v0/equity/history/orders")
