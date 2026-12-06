# Eviction cache

## Problem

Build a bounded in-memory cache with interchangeable least-recently-used (LRU) and
least-frequently-used (LFU) eviction.

## Requirements

### Functional

- `Cache(capacity, policy)` supports `get`, `put`, `delete`, `len`, and `clear`.
- Capacity must be a positive integer; invalid capacities raise `InvalidCapacityError`.
- `get` and `delete` raise `KeyError` for a missing key. Values may be `None`.
- A new key starts at frequency one. A successful read or update counts as an access.
- LRU evicts the least recently accessed key; LFU evicts the least frequently accessed key,
  breaking frequency ties by least recent access.

### Non-functional

- Expected constant-time lookup, insertion, deletion and eviction, assuming constant-time hashing.
- Public cache operations are thread-safe. Each cache owns a fresh, exclusive policy instance.
- Only the Python standard library is needed for the implementation.

## Design

```mermaid
classDiagram
    class Cache {
        +get(key) value
        +put(key, value)
        +delete(key)
        +clear()
        +__len__() int
    }
    class EvictionPolicy {
        <<abstract>>
        +insert(key)
        +touch(key)
        +remove(key)
        +evict() key
        +clear()
    }
    class LRUPolicy
    class LFUPolicy
    class FrequencyBucket
    Cache --> EvictionPolicy
    EvictionPolicy <|-- LRUPolicy
    EvictionPolicy <|-- LFUPolicy
    LFUPolicy *-- FrequencyBucket
```

The cache stores values, while the policy stores keys and selects victims. LRU uses an ordered
mapping. LFU maintains a doubly linked list of nonempty frequency buckets, each an ordered
mapping from least to most recently used; a key-to-bucket map enables constant-time updates.
Removing an entire minimum-frequency bucket needs no scan, even when frequencies have gaps.

## Pattern(s) used and why

**Strategy:** the cache depends on the `EvictionPolicy` abstract interface, so callers inject
LRU, LFU, or another policy without changing cache operations. A policy is mutable and must not
be shared between caches or manipulated separately while attached.

## Complexity

With expected constant-time hash operations, `get`, `put`, `delete`, `len`, and policy eviction
are O(1). `clear` is O(n), including release of stored keys and values. Space is O(n), where n
is the number of cached keys, up to capacity. Key hashing and equality costs are additional.

## Concurrency notes

A per-cache reentrant lock protects values and policy state together, including reads that update
recency or frequency. Operations are atomic individually; sequences of calls are not transactions.
Policies do not provide independent synchronization and must be accessed only by their owning cache.

## Trade-offs

Exact LFU retains access counts for the lifetime of an entry and can favor formerly hot keys.
The linked buckets use more bookkeeping than LRU. Keys must be hashable and should not change
their hash or equality while cached. There is no persistence or distributed coordination.

## Extension ideas

Add time-to-live, frequency aging, or weighted capacity as explicitly specified policies.

## Time taken

n/a: built by an agent, not timed
