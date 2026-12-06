from concurrent.futures import ThreadPoolExecutor
from math import inf
from threading import Barrier

import pytest

from rate_limiter import (
    FixedWindowCounter,
    InvalidLimitError,
    RateLimiter,
    RateLimitStrategy,
    SlidingWindowLog,
    TokenBucket,
)


class FakeClock:
    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds


def test_token_bucket_burst_refill_and_key_isolation() -> None:
    clock = FakeClock()
    limiter = RateLimiter(TokenBucket(3, 2), clock=clock)

    assert limiter.allow("a", 2).remaining == 1
    assert limiter.allow("a").allowed
    denied = limiter.allow("a")
    assert not denied.allowed
    assert denied.retry_after_s == pytest.approx(0.5)
    assert limiter.allow("b", 3).allowed
    clock.advance(0.5)
    assert limiter.allow("a").allowed
    assert not limiter.allow("a").allowed


def test_sliding_window_weighted_retry_and_boundary() -> None:
    clock = FakeClock()
    limiter = RateLimiter(SlidingWindowLog(4, 10), clock=clock)
    assert limiter.allow("a", 2).allowed
    clock.advance(2)
    assert limiter.allow("a", 2).allowed

    denied = limiter.allow("a", 3)
    assert not denied.allowed
    assert denied.retry_after_s == pytest.approx(10)
    clock.advance(8)
    assert not limiter.allow("a", 3).allowed
    clock.advance(2)
    assert limiter.allow("a", 3).remaining == 1


def test_fixed_window_boundary_and_oversized_cost() -> None:
    clock = FakeClock()
    limiter = RateLimiter(FixedWindowCounter(2, 10), clock=clock)
    assert limiter.allow("a", 2).allowed
    clock.advance(9)
    assert limiter.allow("a").retry_after_s == pytest.approx(1)
    impossible = limiter.allow("a", 3)
    assert not impossible.allowed and impossible.retry_after_s == inf
    clock.advance(1)
    assert limiter.allow("a", 2).allowed


@pytest.mark.parametrize(
    "strategy", [TokenBucket(2, 1), SlidingWindowLog(2, 2), FixedWindowCounter(2, 2)]
)
def test_idle_eviction_preserves_live_limits(strategy: object) -> None:
    assert isinstance(strategy, RateLimitStrategy)
    clock = FakeClock()
    limiter = RateLimiter(strategy, clock=clock, idle_timeout_s=0.1)
    assert limiter.allow("key", 2).allowed
    clock.advance(1)
    assert limiter.evict_idle() == 0
    clock.advance(1)
    assert limiter.evict_idle() == 1
    assert limiter.allow("key", 2).allowed


def test_invalid_configuration_and_cost() -> None:
    with pytest.raises(InvalidLimitError):
        TokenBucket(0, 1)
    with pytest.raises(InvalidLimitError):
        SlidingWindowLog(1, 0)
    with pytest.raises(InvalidLimitError):
        FixedWindowCounter(1, inf)
    with pytest.raises(InvalidLimitError):
        RateLimiter(TokenBucket(1, 1), idle_timeout_s=0)
    limiter = RateLimiter(TokenBucket(1, 1))
    for cost in (0, -1, True):
        with pytest.raises(InvalidLimitError):
            limiter.allow("key", cost)


def test_threads_cannot_over_admit() -> None:
    clock = FakeClock()
    limiter = RateLimiter(SlidingWindowLog(5, 60), clock=clock)
    barrier = Barrier(20)

    def request() -> bool:
        barrier.wait()
        return limiter.allow("shared").allowed

    with ThreadPoolExecutor(max_workers=20) as pool:
        results = list(pool.map(lambda _: request(), range(20)))
    assert sum(results) == 5
