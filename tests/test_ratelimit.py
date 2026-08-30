"""Tests for the client-side rate limiter (no real sleeping)."""

from __future__ import annotations

from trading212_extractor.api.ratelimit import RateLimiter


class FakeClock:
    """A controllable monotonic clock; ``sleep`` advances it."""

    def __init__(self) -> None:
        self.now = 0.0
        self.slept: list[float] = []

    def time(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.slept.append(seconds)
        self.now += seconds


def test_first_acquire_does_not_sleep() -> None:
    clock = FakeClock()
    limiter = RateLimiter(min_interval=10.0, clock=clock.time, sleeper=clock.sleep)

    limiter.acquire()

    assert clock.slept == []


def test_second_acquire_waits_the_min_interval() -> None:
    clock = FakeClock()
    limiter = RateLimiter(min_interval=10.0, clock=clock.time, sleeper=clock.sleep)

    limiter.acquire()
    limiter.acquire()

    assert clock.slept == [10.0]


def test_no_wait_when_enough_time_has_passed() -> None:
    clock = FakeClock()
    limiter = RateLimiter(min_interval=10.0, clock=clock.time, sleeper=clock.sleep)

    limiter.acquire()
    clock.now += 30.0
    limiter.acquire()

    assert clock.slept == []


def test_penalize_extends_the_next_allowed_time() -> None:
    clock = FakeClock()
    limiter = RateLimiter(min_interval=10.0, clock=clock.time, sleeper=clock.sleep)

    limiter.acquire()
    limiter.penalize(60.0)
    limiter.acquire()

    assert clock.slept == [60.0]
