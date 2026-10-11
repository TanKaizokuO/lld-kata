# LLD Kata: plan

**One line:** 8 machine-coding problems solved in Python, each in 90 minutes or less, with SOLID classes, a named design pattern, tests and a short trade-offs README.

**Pace:** 2 problems a week, alongside Relay and AgentTrace · **Window:** 2 Oct → 29 Oct 2026 (~25 h total)
**Titles:** Backend · **Spec:** `~/Code/Job_report/resume/projects_to_build.md` §5
**Not a headline project.** It's practice for the 60–120 minute machine-coding rounds at Zepto, CRED, Juspay, Razorpay and Swiggy, kept in a public repo you can link to.

---

## Layout

```
lld-kata/
├── README.md                 # table of problems, patterns used, time taken
├── pyproject.toml            # pytest, ruff, mypy; one CI workflow for all problems
└── problems/
    └── 01_rate_limiter/
        ├── README.md         # requirements, class diagram, pattern, trade-offs, time taken
        ├── src/
        └── tests/
```

## How to do each one (simulate the real round)

1. Read the requirements, then **set a 90-minute timer**.
2. 10 min: list the entities and draw the class diagram (text or Mermaid) in the README.
3. 60 min: implement, with tests as you go.
4. 20 min: edge cases, then write the trade-offs section.
5. Record the actual time. If you went over, note what slowed you down.
6. After the timer, one refactor pass is allowed, in a separate commit.

## Schedule

| Week | Dates | Problems | Pattern to practise | Why it's in the set |
|---|---|---|---|---|
| 1 | 2–8 Oct | **01 Rate limiter** (token bucket, sliding window) | Strategy | Also feeds Relay's limiter |
| 1 | | **02 LRU / LFU cache** | Strategy (eviction policy) | The most-asked LLD question |
| 2 | 9–15 Oct | **03 In-memory KV store with TTL** | Command (for transactions) | Tests TTL and lazy vs active expiry |
| 2 | | **04 Splitwise** | Strategy (split types) | Balance simplification is the twist |
| 3 | 16–22 Oct | **05 Parking lot** | Factory, Strategy (pricing) | The classic |
| 3 | | **06 BookMyShow** | State, locking | **Concurrency on seat booking**: the hard one |
| 4 | 23–29 Oct | **07 Elevator** | State, Observer | Scheduling algorithm choice |
| 4 | | **08 Snake and ladder** | Template method | Extensibility (new piece types) |

Weeks 1–3 overlap with Relay. If time is tight during Relay's crunch (11–16 Oct), move problems 05–06 to the week after instead of skipping them.

## Each problem is done when

- [ ] Solved inside 90 minutes (or the overrun is noted)
- [ ] Classes follow SOLID; the pattern used is named in the README
- [ ] Unit tests pass in CI
- [ ] README has requirements, the class diagram, trade-offs and time taken
- [ ] Merged through a PR

## Repo done when

- [ ] All 8 problems done
- [ ] The root README table lists each problem, its pattern and the time taken
- [ ] CI badge; pushed with `/push-to-gh`
