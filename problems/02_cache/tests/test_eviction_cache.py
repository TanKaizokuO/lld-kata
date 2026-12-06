"""Behavioral tests for both cache eviction strategies."""

from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from typing import Any

import pytest

from eviction_cache import Cache, EvictionPolicy, InvalidCapacityError, LFUPolicy, LRUPolicy


@pytest.mark.parametrize("capacity", [0, -1, True, 1.5])
def test_invalid_capacity(capacity: Any) -> None:
    with pytest.raises(InvalidCapacityError):
        Cache[str, int](capacity, LRUPolicy())


def test_lru_evicts_least_recently_used() -> None:
    cache: Cache[str, int] = Cache(2, LRUPolicy())
    cache.put("a", 1)
    cache.put("b", 2)

    assert cache.get("a") == 1
    cache.put("c", 3)

    with pytest.raises(KeyError):
        cache.get("b")
    assert cache.get("a") == 1
    assert cache.get("c") == 3
    assert len(cache) == 2


def test_lfu_evicts_least_frequent_and_breaks_ties_by_recency() -> None:
    cache: Cache[str, str] = Cache(3, LFUPolicy())
    for key in ("a", "b", "c"):
        cache.put(key, key)
    cache.get("a")
    cache.get("b")
    cache.get("c")
    cache.get("a")

    cache.put("d", "d")

    with pytest.raises(KeyError):
        cache.get("b")
    assert cache.get("a") == "a"
    assert cache.get("c") == "c"
    assert cache.get("d") == "d"


def test_lfu_delete_last_minimum_bucket_with_frequency_gap() -> None:
    cache: Cache[str, int] = Cache(2, LFUPolicy())
    cache.put("a", 1)
    cache.get("a")
    cache.get("a")
    cache.put("b", 2)

    cache.delete("b")
    cache.put("c", 3)
    cache.get("c")
    cache.put("d", 4)

    with pytest.raises(KeyError):
        cache.get("c")
    assert cache.get("a") == 1
    assert cache.get("d") == 4


@pytest.mark.parametrize("policy", [LRUPolicy, LFUPolicy])
def test_update_existing_key_counts_as_access(
    policy: Callable[[], EvictionPolicy[str]],
) -> None:
    cache: Cache[str, int] = Cache(2, policy())
    cache.put("a", 1)
    cache.put("b", 2)

    cache.put("a", 10)
    cache.put("c", 3)

    assert cache.get("a") == 10
    with pytest.raises(KeyError):
        cache.get("b")
    assert len(cache) == 2


@pytest.mark.parametrize("policy", [LRUPolicy, LFUPolicy])
def test_delete_clear_and_missing_keys(policy: Callable[[], EvictionPolicy[str]]) -> None:
    cache: Cache[str, int | None] = Cache(2, policy())
    cache.put("a", None)
    cache.put("b", 2)

    assert cache.get("a") is None
    cache.delete("a")
    with pytest.raises(KeyError):
        cache.delete("a")
    with pytest.raises(KeyError):
        cache.get("a")
    assert len(cache) == 1
    cache.clear()
    assert len(cache) == 0
    cache.put("c", 3)
    assert cache.get("c") == 3


@pytest.mark.parametrize("policy", [LRUPolicy, LFUPolicy])
def test_concurrent_put_and_get_keep_capacity(
    policy: Callable[[], EvictionPolicy[tuple[int, int]]],
) -> None:
    cache: Cache[tuple[int, int], int] = Cache(8, policy())

    def worker(worker_id: int) -> None:
        for index in range(100):
            key = (worker_id, index)
            cache.put(key, index)
            try:
                value = cache.get(key)
            except KeyError:
                continue  # Another worker may have evicted it already.
            assert value == index

    with ThreadPoolExecutor(max_workers=8) as executor:
        list(executor.map(worker, range(8)))

    assert len(cache) == 8
