"""Strategy pattern: a facade delegates each key's decisions to an injected policy."""

from _thread import LockType
from dataclasses import dataclass, field
from math import isfinite
from threading import Lock
from time import monotonic
from typing import Protocol

from .strategies import Decision, InvalidLimitError, RateLimitStrategy


class Clock(Protocol):
    def __call__(self) -> float:
        """Return monotonic time in seconds."""


@dataclass
class _Entry:
    state: object
    last_seen: float
    lock: LockType = field(default_factory=Lock)
    users: int = 0


class RateLimiter:
    def __init__(
        self,
        strategy: RateLimitStrategy,
        *,
        clock: Clock = monotonic,
        idle_timeout_s: float = 300.0,
    ) -> None:
        if not isfinite(idle_timeout_s) or idle_timeout_s <= 0:
            raise InvalidLimitError("idle timeout must be finite and positive")
        self._strategy = strategy
        self._clock = clock
        self._idle_timeout_s = max(idle_timeout_s, strategy.idle_after_s)
        self._entries: dict[str, _Entry] = {}
        self._entries_lock = Lock()

    def _evict_locked(self, now: float) -> int:
        expired = [
            key
            for key, entry in self._entries.items()
            if entry.users == 0 and now - entry.last_seen >= self._idle_timeout_s
        ]
        for key in expired:
            del self._entries[key]
        return len(expired)

    def evict_idle(self) -> int:
        """Remove safely expired idle keys and return the number removed."""
        with self._entries_lock:
            return self._evict_locked(self._clock())

    def allow(self, key: str, cost: int = 1) -> Decision:
        if isinstance(cost, bool) or not isinstance(cost, int) or cost <= 0:
            raise InvalidLimitError("cost must be a positive integer")
        with self._entries_lock:
            now = self._clock()
            self._evict_locked(now)
            entry = self._entries.get(key)
            if entry is None:
                entry = _Entry(self._strategy.new_state(now), now)
                self._entries[key] = entry
            entry.users += 1
        try:
            with entry.lock:
                return self._strategy.decide(entry.state, self._clock(), cost)
        finally:
            with self._entries_lock:
                entry.last_seen = self._clock()
                entry.users -= 1
