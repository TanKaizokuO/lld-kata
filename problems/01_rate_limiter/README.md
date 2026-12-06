# Rate limiter

## Problem

Limit the rate at which independent keys consume a shared policy's allowance.

## Requirements

**Functional:** Support token bucket, sliding-window log and fixed-window counter policies. Return an immutable decision containing `allowed`, `retry_after_s` and integer `remaining`; accept positive integer costs and isolate keys. Reject invalid configurations and costs with `InvalidLimitError`. An impossible request (cost greater than capacity) is denied with an infinite retry time. Evict idle keys without granting an early reset.

**Non-functional:** Support concurrent callers without over-admission, use an injectable monotonic clock, and keep the implementation independent of external services.

## Design

```mermaid
classDiagram
    class RateLimiter {
        +allow(key, cost) Decision
        +evict_idle() int
    }
    class RateLimitStrategy {
        <<abstract>>
        +new_state(now) object
        +decide(state, now, cost) Decision
        +idle_after_s float
    }
    class TokenBucket
    class SlidingWindowLog
    class FixedWindowCounter
    class Decision {
        +allowed bool
        +retry_after_s float
        +remaining int
    }
    class Clock {
        <<protocol>>
        +__call__() float
    }
    RateLimiter --> RateLimitStrategy
    RateLimiter --> Clock
    RateLimiter --> Decision
    RateLimitStrategy <|-- TokenBucket
    RateLimitStrategy <|-- SlidingWindowLog
    RateLimitStrategy <|-- FixedWindowCounter
```

```python
from rate_limiter import RateLimiter, TokenBucket

limiter = RateLimiter(TokenBucket(capacity=10, rate=2))  # tokens per second
result = limiter.allow("customer-123", cost=2)
if not result.allowed:
    print(result.retry_after_s)
```

The source directory must be on `PYTHONPATH` when running this example. The default clock is `time.monotonic`; injected clocks must also be monotonic. Fixed windows are aligned to multiples of `window_s` on that clock. Sliding windows include events strictly newer than `now - window_s`. A denied decision's retry time is the earliest time the request could succeed assuming no further successful requests for that key.

## Pattern(s) used and why

**Strategy:** `RateLimitStrategy` separates the facade's per-key lifecycle and synchronization from the algorithm. Each policy creates and updates its own per-key state, so policies can be exchanged without changing callers.

## Complexity

Let `K` be the number of tracked keys and `E` the number of unexpired events for a key. Each call scans `K` entries for idle eviction. Token bucket and fixed-window decisions are O(1); sliding-window decisions are O(E) worst case to expire or inspect events, with expired events removed once. Memory is O(K) for bucket/counter and O(K + E_total) for the log. Explicit eviction is O(K).

## Concurrency notes

A short registry lock protects the key map and active-user counts; a separate lock serializes decisions for each key. Active and waiting users pin their entry, so eviction cannot replace its lock during a decision. Different keys can evaluate concurrently. This is an in-process limiter, not a distributed one.

## Trade-offs

The idle retention period is at least the time required for any state to become equivalent to a fresh state, even if a shorter timeout is requested. Automatic scans keep idle state bounded during traffic but add O(K) work per call; explicitly call `evict_idle()` when traffic stops. Sliding logs are exact but use memory proportional to successful requests; fixed windows use constant memory but permit bursts across boundaries. Token bucket allows bursts while enforcing a refill rate over time.

## Extension ideas

Use a deadline heap or background sweeper for large key sets; add a shared atomic backend for multiple processes; expose metrics and configurable policy selection per tenant.

## Time taken

n/a: built by an agent, not timed
