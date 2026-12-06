"""Command pattern: each mutation records an inverse for transaction rollback."""

from __future__ import annotations

import heapq
import math
from collections.abc import Callable
from dataclasses import dataclass
from time import monotonic
from typing import Generic, TypeVar

Clock = Callable[[], float]
V = TypeVar("V")


class InvalidTTLError(ValueError):
    """A TTL must be positive and finite."""


class TransactionError(RuntimeError):
    """A transaction operation requires an active transaction."""


@dataclass(frozen=True)
class _Entry(Generic[V]):
    value: V
    expires_at: float | None
    version: int


@dataclass(frozen=True)
class _UndoCommand(Generic[V]):
    key: str
    previous: _Entry[V] | None

    def undo(self, store: KVStore[V], now: float) -> None:
        previous = self.previous
        if previous is None or (previous.expires_at is not None and previous.expires_at <= now):
            store._entries.pop(self.key, None)
        else:
            store._restore(self.key, previous)


class KVStore(Generic[V]):
    """A single-threaded store with immediately visible nested transactions.

    Missing keys return None from get; use exists to distinguish a stored None.
    TTL is relative to the injected monotonic clock and expires at the boundary.
    """

    def __init__(self, clock: Clock = monotonic) -> None:
        self._clock = clock
        self._entries: dict[str, _Entry[V]] = {}
        self._expiry_heap: list[tuple[float, int, str]] = []
        self._version = 0
        self._transactions: list[list[_UndoCommand[V]]] = []

    def _restore(self, key: str, entry: _Entry[V]) -> None:
        self._version += 1
        restored = _Entry(entry.value, entry.expires_at, self._version)
        self._entries[key] = restored
        if restored.expires_at is not None:
            heapq.heappush(self._expiry_heap, (restored.expires_at, restored.version, key))

    def _live_entry(self, key: str, now: float) -> _Entry[V] | None:
        entry = self._entries.get(key)
        if entry is not None and entry.expires_at is not None and entry.expires_at <= now:
            del self._entries[key]
            return None
        return entry

    def _record(self, key: str, previous: _Entry[V] | None) -> None:
        if self._transactions:
            self._transactions[-1].append(_UndoCommand(key, previous))

    def set(self, key: str, value: V, ttl: float | None = None) -> None:
        if ttl is not None and (not math.isfinite(ttl) or ttl <= 0):
            raise InvalidTTLError("ttl must be positive and finite")
        now = self._clock()
        previous = self._live_entry(key, now)
        self._record(key, previous)
        self._restore(key, _Entry(value, None if ttl is None else now + ttl, 0))

    def get(self, key: str) -> V | None:
        entry = self._live_entry(key, self._clock())
        return None if entry is None else entry.value

    def delete(self, key: str) -> bool:
        entry = self._live_entry(key, self._clock())
        if entry is None:
            return False
        self._record(key, entry)
        del self._entries[key]
        return True

    def exists(self, key: str) -> bool:
        return self._live_entry(key, self._clock()) is not None

    def keys(self) -> list[str]:
        self.purge_expired()
        return list(self._entries)

    def purge_expired(self) -> int:
        now = self._clock()
        removed = 0
        while self._expiry_heap and self._expiry_heap[0][0] <= now:
            _, version, key = heapq.heappop(self._expiry_heap)
            entry = self._entries.get(key)
            if entry is not None and entry.version == version:
                del self._entries[key]
                removed += 1
        return removed

    def __len__(self) -> int:
        self.purge_expired()
        return len(self._entries)

    def begin(self) -> None:
        self._transactions.append([])

    def commit(self) -> None:
        if not self._transactions:
            raise TransactionError("no active transaction")
        commands = self._transactions.pop()
        if self._transactions:
            self._transactions[-1].extend(commands)

    def rollback(self) -> None:
        if not self._transactions:
            raise TransactionError("no active transaction")
        commands = self._transactions.pop()
        now = self._clock()
        for command in reversed(commands):
            command.undo(self, now)
