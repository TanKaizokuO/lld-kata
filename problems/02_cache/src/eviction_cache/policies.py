"""Strategy pattern: O(1) LRU and LFU eviction policies."""

from abc import ABC, abstractmethod
from collections import OrderedDict
from typing import Generic, TypeVar

K = TypeVar("K")


class EvictionPolicy(ABC, Generic[K]):
    """Track keys for one cache; methods are called under that cache's lock."""

    @abstractmethod
    def insert(self, key: K) -> None:
        """Track a newly inserted key."""

    @abstractmethod
    def touch(self, key: K) -> None:
        """Record a successful read or update."""

    @abstractmethod
    def remove(self, key: K) -> None:
        """Stop tracking a key known to be present."""

    @abstractmethod
    def evict(self) -> K:
        """Remove and return the next victim from a nonempty policy."""

    @abstractmethod
    def clear(self) -> None:
        """Stop tracking all keys."""


class LRUPolicy(EvictionPolicy[K]):
    def __init__(self) -> None:
        self._keys: OrderedDict[K, None] = OrderedDict()

    def insert(self, key: K) -> None:
        self._keys[key] = None

    def touch(self, key: K) -> None:
        self._keys.move_to_end(key)

    def remove(self, key: K) -> None:
        del self._keys[key]

    def evict(self) -> K:
        key, _ = self._keys.popitem(last=False)
        return key

    def clear(self) -> None:
        self._keys.clear()


class _Bucket(Generic[K]):
    def __init__(self, frequency: int) -> None:
        self.frequency = frequency
        self.keys: OrderedDict[K, None] = OrderedDict()
        self.prev: _Bucket[K] | None = None
        self.next: _Bucket[K] | None = None


class LFUPolicy(EvictionPolicy[K]):
    """Frequency buckets form an ordered linked list; keys are ordered by recency."""

    def __init__(self) -> None:
        self._head: _Bucket[K] | None = None
        self._locations: dict[K, _Bucket[K]] = {}

    def _unlink(self, bucket: _Bucket[K]) -> None:
        if bucket.prev is None:
            self._head = bucket.next
        else:
            bucket.prev.next = bucket.next
        if bucket.next is not None:
            bucket.next.prev = bucket.prev

    def insert(self, key: K) -> None:
        if self._head is None or self._head.frequency != 1:
            bucket: _Bucket[K] = _Bucket(1)
            bucket.next = self._head
            if self._head is not None:
                self._head.prev = bucket
            self._head = bucket
        self._head.keys[key] = None
        self._locations[key] = self._head

    def touch(self, key: K) -> None:
        old = self._locations[key]
        new = old.next
        if new is None or new.frequency != old.frequency + 1:
            new = _Bucket(old.frequency + 1)
            new.prev = old
            new.next = old.next
            if old.next is not None:
                old.next.prev = new
            old.next = new
        del old.keys[key]
        new.keys[key] = None
        self._locations[key] = new
        if not old.keys:
            self._unlink(old)

    def remove(self, key: K) -> None:
        bucket = self._locations.pop(key)
        del bucket.keys[key]
        if not bucket.keys:
            self._unlink(bucket)

    def evict(self) -> K:
        if self._head is None:
            raise KeyError("cannot evict from an empty policy")
        key, _ = self._head.keys.popitem(last=False)
        del self._locations[key]
        if not self._head.keys:
            self._unlink(self._head)
        return key

    def clear(self) -> None:
        self._head = None
        self._locations.clear()
