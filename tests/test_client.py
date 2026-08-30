"""Tests for the Trading212 HTTP client using an httpx mock transport."""

from __future__ import annotations

from datetime import UTC, datetime

import httpx
import pytest

from trading212_extractor.api.client import (
    DEFAULT_BACKOFF_SECONDS,
    ApiError,
    AuthError,
    Trading212Client,
    _retry_after,
)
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


def test_retry_after_numeric_seconds() -> None:
    response = httpx.Response(429, headers={"retry-after": "45"})
    assert _retry_after(response, now=1_700_000_000.0) == 45.0


def test_retry_after_http_date_is_honoured() -> None:
    now = datetime(2026, 10, 21, 7, 28, 0, tzinfo=UTC)
    response = httpx.Response(429, headers={"retry-after": "Wed, 21 Oct 2026 07:29:00 GMT"})
    assert _retry_after(response, now=now.timestamp()) == 60.0


def test_x_ratelimit_reset_small_value_is_a_delta() -> None:
    response = httpx.Response(429, headers={"x-ratelimit-reset": "30"})
    assert _retry_after(response, now=1_700_000_000.0) == 30.0


def test_x_ratelimit_reset_absolute_epoch_is_converted_to_delta() -> None:
    # A reset expressed as an absolute Unix epoch must not push backoff decades out.
    response = httpx.Response(429, headers={"x-ratelimit-reset": "1700000030"})
    assert _retry_after(response, now=1_700_000_000.0) == 30.0


def test_retry_after_falls_back_to_default_when_unparseable() -> None:
    response = httpx.Response(429, headers={"retry-after": "soon"})
    assert _retry_after(response, now=1_700_000_000.0) == DEFAULT_BACKOFF_SECONDS
