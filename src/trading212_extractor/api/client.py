"""HTTP client for the Trading212 public REST API.

Authentication uses the legacy raw-key scheme: the API key is sent verbatim in
the ``Authorization`` header (no ``Bearer`` / ``Basic`` prefix). One key
authenticates exactly one account.

The client exposes a single ``get(path)`` method returning parsed JSON, which is
all cursor pagination needs: start at a base path and follow ``nextPagePath``.
Requests are spaced by a :class:`RateLimiter`; ``429`` responses back off using
``Retry-After`` / ``x-ratelimit-reset`` and are retried.
"""

from __future__ import annotations

import logging
from typing import Any

import httpx

from trading212_extractor.api.ratelimit import RateLimiter

logger = logging.getLogger("trading212_extractor.api")

DEFAULT_TIMEOUT_SECONDS = 30.0
DEFAULT_MAX_RETRIES = 5
DEFAULT_BACKOFF_SECONDS = 10.0


class ApiError(RuntimeError):
    """Raised when the API returns an error or an unusable response."""


class AuthError(ApiError):
    """Raised on ``401``/``403`` — a bad or unauthorized API key."""


class Trading212Client:
    """A rate-limited, single-account Trading212 API client."""

    def __init__(
        self,
        base_url: str,
        api_key: str,
        *,
        rate_limiter: RateLimiter,
        transport: httpx.BaseTransport | None = None,
        timeout: float = DEFAULT_TIMEOUT_SECONDS,
        max_retries: int = DEFAULT_MAX_RETRIES,
    ) -> None:
        self._rate_limiter = rate_limiter
        self._max_retries = max_retries
        self._client = httpx.Client(
            base_url=base_url,
            headers={"Authorization": api_key},
            timeout=timeout,
            transport=transport,
        )

    def __enter__(self) -> Trading212Client:
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()

    def close(self) -> None:
        self._client.close()

    def get(self, path: str) -> dict[str, Any]:
        """GET ``path`` and return the JSON body, honouring the rate limit."""
        for attempt in range(self._max_retries + 1):
            self._rate_limiter.acquire()
            response = self._client.get(path)

            if response.status_code == httpx.codes.TOO_MANY_REQUESTS:
                delay = _retry_after(response)
                logger.warning("rate limited on %s; backing off %.0fs", path, delay)
                self._rate_limiter.penalize(delay)
                if attempt < self._max_retries:
                    continue
                raise ApiError(f"rate limited after {self._max_retries} retries: {path}")

            if response.status_code in (httpx.codes.UNAUTHORIZED, httpx.codes.FORBIDDEN):
                raise AuthError(
                    f"authentication failed ({response.status_code}) for {path}; "
                    "check the account's API key and its scopes"
                )

            if response.status_code >= httpx.codes.BAD_REQUEST:
                raise ApiError(f"request to {path} failed: {response.status_code} {response.text}")

            return _json_body(response, path)

        raise ApiError(f"request to {path} exhausted retries")


def _retry_after(response: httpx.Response) -> float:
    """Derive a backoff (seconds) from ``Retry-After`` / ``x-ratelimit-reset``."""
    for header in ("retry-after", "x-ratelimit-reset"):
        value = response.headers.get(header)
        if value:
            try:
                return max(float(value), 0.0)
            except ValueError:
                continue
    return DEFAULT_BACKOFF_SECONDS


def _json_body(response: httpx.Response, path: str) -> dict[str, Any]:
    try:
        body: Any = response.json()
    except ValueError as exc:
        raise ApiError(f"non-JSON response from {path}: {exc}") from exc
    if not isinstance(body, dict):
        raise ApiError(f"expected a JSON object from {path}, got {type(body).__name__}")
    return body
