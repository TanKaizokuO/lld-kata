"""Behavioral tests for the TTL store and Command transactions."""

import pytest

from kv_store import InvalidTTLError, KVStore, TransactionError


class FakeClock:
    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        return self.now


def test_basic_operations_and_none_values() -> None:
    store: KVStore[str | None] = KVStore()
    store.set("a", "first")
    store.set("b", None)
    store.set("a", "updated")

    assert store.get("a") == "updated"
    assert store.get("b") is None and store.exists("b")
    assert set(store.keys()) == {"a", "b"}
    assert len(store) == 2
    assert store.delete("a")
    assert not store.delete("a")
    assert not store.exists("a")


def test_ttl_boundary_and_lazy_expiry() -> None:
    clock = FakeClock()
    store: KVStore[str] = KVStore(clock)
    store.set("key", "value", ttl=5)
    clock.now = 4.999
    assert store.get("key") == "value"
    clock.now = 5
    assert store.get("key") is None
    assert not store.exists("key")
    assert store.purge_expired() == 0
    assert len(store) == 0


def test_active_purge_ignores_stale_heap_records() -> None:
    clock = FakeClock()
    store: KVStore[str] = KVStore(clock)
    store.set("overwritten", "old", ttl=2)
    store.set("overwritten", "new", ttl=10)
    store.set("permanent", "old", ttl=2)
    store.set("permanent", "new")
    store.set("expired", "value", ttl=2)
    clock.now = 2

    assert store.purge_expired() == 1
    assert set(store.keys()) == {"overwritten", "permanent"}
    assert store.get("overwritten") == "new"
    assert len(store) == 2
    clock.now = 10
    assert store.keys() == ["permanent"]


def test_nested_commit_and_rollback() -> None:
    store: KVStore[str] = KVStore()
    store.set("original", "before")
    store.begin()
    store.set("original", "outer")
    store.begin()
    store.delete("original")
    store.set("inner", "value")
    store.commit()
    assert not store.exists("original")
    store.rollback()

    assert store.get("original") == "before"
    assert not store.exists("inner")

    store.begin()
    store.set("original", "committed")
    store.begin()
    store.set("original", "discarded")
    store.rollback()
    assert store.get("original") == "committed"
    store.commit()
    assert store.get("original") == "committed"


def test_rollback_restores_original_deadline_without_resurrection() -> None:
    clock = FakeClock()
    store: KVStore[str] = KVStore(clock)
    store.set("key", "old", ttl=5)
    store.begin()
    clock.now = 2
    store.set("key", "new", ttl=20)
    clock.now = 4
    store.rollback()
    assert store.get("key") == "old"
    clock.now = 5
    assert store.purge_expired() == 1
    assert not store.exists("key")

    store.set("key", "short", ttl=2)
    store.begin()
    store.delete("key")
    clock.now = 7
    store.rollback()
    assert not store.exists("key")


def test_invalid_operations_do_not_mutate_store() -> None:
    store: KVStore[str] = KVStore()
    store.set("key", "value")
    for ttl in (0.0, -1.0, float("inf"), float("nan")):
        with pytest.raises(InvalidTTLError):
            store.set("key", "new", ttl=ttl)
    assert store.get("key") == "value"
    with pytest.raises(TransactionError):
        store.commit()
    with pytest.raises(TransactionError):
        store.rollback()
