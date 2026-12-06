# In-memory key-value store

## Problem

Build a key-value store with time-to-live expiration and nested, undoable transactions.

## Requirements

### Functional

- Set, get, delete, check existence and list string keys, with arbitrary typed values.
- Optionally expire a value after a positive, finite TTL in seconds. Expiration occurs at the deadline, using an injected monotonic clock. Reads expire lazily; `purge_expired()` actively removes due keys and returns the number removed. `len(store)` and `keys()` report only live keys.
- `begin`, `commit` and `rollback` support nested transactions. Writes are immediately visible; committing a child makes its changes part of its parent, while rollback reverses that level's changes. Closing a nonexistent transaction raises `TransactionError`.
- Rollback restores the previous absolute expiration deadline, not a fresh TTL. A previously expired value is never resurrected. Invalid TTLs raise `InvalidTTLError`.
- `get` returns `None` for a missing key; use `exists` to distinguish a stored `None`. `delete` returns whether a live key was removed.

### Non-functional

- Use only the standard library for the implementation, with an injectable clock for deterministic tests.
- Use a min-heap to find expirations without scanning all keys.

## Design

```mermaid
classDiagram
    class KVStore {
        +set(key, value, ttl)
        +get(key)
        +delete(key)
        +exists(key)
        +keys()
        +purge_expired()
        +begin()
        +commit()
        +rollback()
    }
    class _UndoCommand {
        +undo(store, now)
    }
    class _Entry {
        value
        expires_at
        version
    }
    KVStore "1" *-- "*" _UndoCommand : transaction logs
    KVStore "1" *-- "*" _Entry : live values
    _UndoCommand --> _Entry : previous value
```

## Pattern(s) used and why

**Command:** each mutation in a transaction records an undo command with the prior entry. Reverse-order execution restores the previous state, while merging child logs into the parent lets an outer rollback undo committed inner work.

## Complexity

A read or existence check is O(1). A set or undo with a TTL costs O(log H), where H is the heap size; otherwise it is O(1). Purging P due heap records costs O(P log H). Listing keys costs O(N + P log H), and counting costs O(P log H). A rollback costs O(C log H) in the worst case for C recorded changes; an inner commit takes O(C) to append its commands to the parent. Space is O(N + H + C), with N entries and C commands across open transactions.

## Concurrency notes

The store is single-threaded and provides no synchronization or isolation between concurrent callers. Externally serialize all operations if sharing an instance.

## Trade-offs

Lazy deletion leaves stale heap records until their deadlines, including when keys are overwritten or deleted. Version numbers prevent stale records from deleting newer values. Values are held by reference, so mutating an object in place is outside transaction undo semantics. Expiry is evaluated against real elapsed clock time even during transactions; rollback never extends a deadline.

## Extension ideas

Add heap compaction for overwrite-heavy workloads, locking or isolation for shared instances, persistence, and a background expiration scheduler.

## Time taken

n/a: built by an agent, not timed
