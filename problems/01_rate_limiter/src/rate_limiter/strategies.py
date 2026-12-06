"""Strategy pattern: interchangeable algorithms operate on independent per-key state."""

from abc import ABC, abstractmethod
from collections import deque
from dataclasses import dataclass, field
from math import floor, inf, isfinite
from typing import cast


class InvalidLimitError(ValueError):
    """A limiter configuration or request cost is invalid."""


@dataclass(frozen=True)
class Decision:
    allowed: bool
    retry_after_s: float
    remaining: int


class RateLimitStrategy(ABC):
    """Stateless policy; the facade serializes access to each key's state."""

    @property
    @abstractmethod
    def idle_after_s(self) -> float:
        """Time after which an untouched state is equivalent to a fresh state."""

    @abstractmethod
    def new_state(self, now: float) -> object:
        """Create state for one key."""

    @abstractmethod
    def decide(self, state: object, now: float, cost: int) -> Decision:
        """Evaluate and, if allowed, consume the requested cost."""


def _validate(limit: int, duration: float) -> None:
    if isinstance(limit, bool) or not isinstance(limit, int) or limit <= 0:
        raise InvalidLimitError("capacity or limit must be a positive integer")
    if not isfinite(duration) or duration <= 0:
        raise InvalidLimitError("rate or window must be finite and positive")


@dataclass
class _BucketState:
    tokens: float
    updated: float


class TokenBucket(RateLimitStrategy):
    def __init__(self, capacity: int, rate: float) -> None:
        _validate(capacity, rate)
        self.capacity = capacity
        self.rate = rate

    @property
    def idle_after_s(self) -> float:
        return self.capacity / self.rate

    def new_state(self, now: float) -> object:
        return _BucketState(float(self.capacity), now)

    def decide(self, state: object, now: float, cost: int) -> Decision:
        bucket = cast(_BucketState, state)
        bucket.tokens = min(self.capacity, bucket.tokens + (now - bucket.updated) * self.rate)
        bucket.updated = now
        if cost > self.capacity:
            return Decision(False, inf, floor(bucket.tokens))
        if bucket.tokens < cost:
            return Decision(False, (cost - bucket.tokens) / self.rate, floor(bucket.tokens))
        bucket.tokens -= cost
        return Decision(True, 0.0, floor(bucket.tokens))


@dataclass
class _LogState:
    events: deque[tuple[float, int]] = field(default_factory=deque)
    used: int = 0


class SlidingWindowLog(RateLimitStrategy):
    def __init__(self, limit: int, window_s: float) -> None:
        _validate(limit, window_s)
        self.limit = limit
        self.window_s = window_s

    @property
    def idle_after_s(self) -> float:
        return self.window_s

    def new_state(self, now: float) -> object:
        return _LogState()

    def decide(self, state: object, now: float, cost: int) -> Decision:
        log = cast(_LogState, state)
        while log.events and log.events[0][0] <= now - self.window_s:
            _, expired = log.events.popleft()
            log.used -= expired
        remaining = self.limit - log.used
        if cost > self.limit:
            return Decision(False, inf, remaining)
        if cost > remaining:
            needed = cost - remaining
            for timestamp, used in log.events:
                needed -= used
                if needed <= 0:
                    return Decision(False, timestamp + self.window_s - now, remaining)
            raise AssertionError("window accounting is inconsistent")
        log.events.append((now, cost))
        log.used += cost
        return Decision(True, 0.0, self.limit - log.used)


@dataclass
class _CounterState:
    window: int
    used: int = 0


class FixedWindowCounter(RateLimitStrategy):
    def __init__(self, limit: int, window_s: float) -> None:
        _validate(limit, window_s)
        self.limit = limit
        self.window_s = window_s

    @property
    def idle_after_s(self) -> float:
        return self.window_s

    def new_state(self, now: float) -> object:
        return _CounterState(floor(now / self.window_s))

    def decide(self, state: object, now: float, cost: int) -> Decision:
        counter = cast(_CounterState, state)
        window = floor(now / self.window_s)
        if counter.window != window:
            counter.window = window
            counter.used = 0
        remaining = self.limit - counter.used
        if cost > self.limit:
            return Decision(False, inf, remaining)
        if cost > remaining:
            return Decision(False, (window + 1) * self.window_s - now, remaining)
        counter.used += cost
        return Decision(True, 0.0, self.limit - counter.used)
