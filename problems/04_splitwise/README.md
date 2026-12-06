# Splitwise

## Problem

Record shared expenses and produce transfers that settle the resulting net debts.

## Requirements

### Functional

- Split positive integer minor-unit amounts equally, by exact shares, or by Decimal percentages.
- Distribute indivisible units deterministically and reject invalid splits before changing balances.
- Return net balances and a simplified set of transfers; record partial or full settlements.

### Non-functional

- Never represent money as floating-point values; preserve the total exactly.
- Keep split algorithms interchangeable and make results deterministic for fixed inputs.

## Design

```mermaid
classDiagram
    class ExpenseManager {
        +add_expense(payer, amount, participants, strategy)
        +balances()
        +simplify_debts()
        +settle(a, b, amount)
    }
    class SplitStrategy {
        <<abstract>>
        +split(amount, participants)
    }
    class EqualSplit
    class ExactSplit
    class PercentSplit
    ExpenseManager ..> SplitStrategy
    SplitStrategy <|-- EqualSplit
    SplitStrategy <|-- ExactSplit
    SplitStrategy <|-- PercentSplit
```

Balances are net positions: positive means owed, negative means owing. Participants and payers
are nonempty names. The payer need not participate. Equal-split remainders go to participants
in input order. Percentage shares use largest remainders, breaking ties in input order; the
percentage mapping uses `Decimal` values. For example:

```python
from splitwise import EqualSplit, ExpenseManager

manager = ExpenseManager()
manager.add_expense("Ada", 101, ["Ada", "Lin"], EqualSplit())
assert manager.balances() == {"Ada": 50, "Lin": -50}
assert manager.simplify_debts() == [("Lin", "Ada", 50)]
manager.settle("Lin", "Ada", 50)
```

`settle(a, b, amount)` records a payment from net debtor `a` to net creditor `b`; it cannot
exceed either outstanding net position. Simplification only proposes transfers and does not
change the ledger. A caller must record payments separately.

## Pattern(s) used and why

**Strategy:** `SplitStrategy` encapsulates allocation rules, allowing the manager to accept
new split types without modifying its accounting logic. Strategy output is validated before
any balances are mutated.

## Complexity

For `p` participants, equal and exact splits take O(p), and percentage splits take O(p log p)
due to remainder sorting. Adding an expense uses O(p) space and additionally costs the chosen
strategy's time. For `n` known users, simplification uses O(n) space and O(n log n) time;
balances takes O(n), and settlement takes O(1).

## Concurrency notes

The in-memory manager is not thread-safe. Callers sharing it between threads must serialize
operations, including reading balances and applying settlements.

## Trade-offs

Only net balances are retained; individual expense history and original bilateral obligations
cannot be reconstructed. The greedy heap algorithm preserves all net balances and produces at
most `n - 1` transfers, but does not guarantee a globally minimum transfer count. One currency
is assumed; precision is defined by the caller's choice of minor unit.

## Extension ideas

Add an immutable expense and payment history, currency-aware accounts, persistence, and
transactional concurrency control.

## Time taken

n/a: built by an agent, not timed
