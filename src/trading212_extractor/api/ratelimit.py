"""Client-side rate limiting for the Trading212 history endpoints.

The history endpoints permit 6 requests per minute per account, so a minimum
spacing of 10 seconds between requests keeps a full-history pull within budget.
The limiter also accepts a server-advised "reset" hint (from
``x-ratelimit-reset`` or a ``429`` response) to wait longer when told to.

The clock and sleep functions are injectable so tests run without real delays.
"""

from __future__ import annotations

from collections.abc import Callable

# 6 requests / 60s => one request every 10 seconds.
DEFAULT_MIN_INTERVAL_SECONDS = 10.0

Clock = Callable[[], float]
Sleeper = Callable[[float], None]


class RateLimiter:
    """Enforces a minimum interval between successive requests."""

    def __init__(
        self,
        *,
        min_interval: float = DEFAULT_MIN_INTERVAL_SECONDS,
        clock: Clock,
        sleeper: Sleeper,
    ) -> None:
        self._min_interval = min_interval
        self._clock = clock
        self._sleep = sleeper
        self._next_allowed: float = clock()

    def acquire(self) -> None:
        """Block until the next request is permitted, then reserve the slot."""
        now = self._clock()
        wait = self._next_allowed - now
        if wait > 0:
            self._sleep(wait)
            now = self._clock()
        self._next_allowed = now + self._min_interval

    def penalize(self, retry_after_seconds: float) -> None:
        """Push the next allowed time out by ``retry_after_seconds`` from now."""
        candidate = self._clock() + max(retry_after_seconds, 0.0)
        self._next_allowed = max(self._next_allowed, candidate)
