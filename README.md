# LLD Kata

[![CI](https://github.com/TanKaizokuO/lld-kata/actions/workflows/ci.yml/badge.svg)](https://github.com/TanKaizokuO/lld-kata/actions/workflows/ci.yml)

Eight machine-coding (low-level design) problems in Python, the kind asked in 60 to 120 minute rounds at product companies. Each one has SOLID classes, a named design pattern, unit tests (including a real concurrency test where the problem needs one) and a short trade-offs write-up. Solutions use the standard library only.

## Problems

| # | Problem | Pattern(s) | The interesting part |
|---|---|---|---|
| 01 | [Rate limiter](problems/01_rate_limiter) | Strategy | token bucket, sliding window log and fixed window behind one facade; per-key locks |
| 02 | [LRU / LFU cache](problems/02_cache) | Strategy (eviction policy) | both policies in O(1); LFU frequency buckets with recency tie-break |
| 03 | [In-memory KV store with TTL](problems/03_kv_store) | Command | lazy plus active expiry; nested transactions that restore TTLs on rollback |
| 04 | [Splitwise](problems/04_splitwise) | Strategy (split types) | integer money, remainder distribution, debt simplification with heaps |
| 05 | [Parking lot](problems/05_parking_lot) | Factory, Strategy (pricing, allocation) | spot sizing rules, fee maths, no double allocation under threads |
| 06 | [BookMyShow](problems/06_bookmyshow) | State, locking | all-or-nothing seat holds with expiry; threads racing for one seat, exactly one wins |
| 07 | [Elevator](problems/07_elevator) | State, Observer, Strategy (dispatch) | nearest-car and direction-aware LOOK scheduling on a deterministic tick |
| 08 | [Snake and ladder](problems/08_snake_and_ladder) | Template method | turn skeleton with hooks, injectable dice, extensible board entities |

Every problem README has: requirements, a Mermaid class diagram, the pattern and why, complexity, concurrency notes, trade-offs and extension ideas. Timing is not recorded for these reference solutions.

## Layout

```
problems/NN_name/
  README.md        requirements, design, trade-offs
  src/<package>/   the solution (importable package)
  tests/           pytest tests for that problem
```

The numeric directory names are not importable, so `pyproject.toml` puts each `src/` on the pytest path explicitly.

## Run it

```bash
uv sync
uv run pytest            # all problems
uv run ruff check .      # lint
uv run mypy              # strict type check
```

CI runs lint, format check, strict mypy and the tests on every push and pull request.
