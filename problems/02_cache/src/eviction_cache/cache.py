"""A bounded cache delegating eviction to a Strategy policy."""

from threading import RLock
from typing import Generic, TypeVar

from .policies import EvictionPolicy

K = TypeVar("K")
V = TypeVar("V")


class InvalidCapacityError(ValueError):
    """A cache capacity must be a positive integer."""


class Cache(Generic[K, V]):
    """Thread-safe cache; supply a fresh policy instance exclusively for this cache."""

    def __init__(self, capacity: int, policy: EvictionPolicy[K]) -> None:
        if not isinstance(capacity, int) or isinstance(capacity, bool) or capacity <= 0:
            raise InvalidCapacityError("capacity must be a positive integer")
        self._capacity = capacity
        self._policy = policy
        self._values: dict[K, V] = {}
        self._lock = RLock()

    def get(self, key: K) -> V:
        """Return and touch a key, raising KeyError when it is absent."""
        with self._lock:
            value = self._values[key]
            self._policy.touch(key)
            return value

    def put(self, key: K, value: V) -> None:
        """Insert a value or update and touch an existing key."""
        with self._lock:
            if key in self._values:
                self._values[key] = value
                self._policy.touch(key)
                return
            if len(self._values) == self._capacity:
                del self._values[self._policy.evict()]
            self._values[key] = value
            self._policy.insert(key)

    def delete(self, key: K) -> None:
        """Remove a key, raising KeyError when it is absent."""
        with self._lock:
            del self._values[key]
            self._policy.remove(key)

    def clear(self) -> None:
        with self._lock:
            self._values.clear()
            self._policy.clear()

    def __len__(self) -> int:
        with self._lock:
            return len(self._values)
