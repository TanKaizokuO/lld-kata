"""Split expenses using the Strategy pattern and settle net balances."""

from abc import ABC, abstractmethod
from collections.abc import Mapping, Sequence
from decimal import Decimal
from fractions import Fraction
from heapq import heapify, heappop, heappush


class SplitwiseError(ValueError):
    """Base class for invalid expense and settlement operations."""


class InvalidSplitError(SplitwiseError):
    """An expense or its split is invalid."""


class InvalidSettlementError(SplitwiseError):
    """A settlement cannot be applied to the current balances."""


def _validate(amount: int, participants: Sequence[str]) -> None:
    if isinstance(amount, bool) or not isinstance(amount, int) or amount <= 0:
        raise InvalidSplitError("amount must be a positive integer in minor units")
    if not participants or any(not name for name in participants):
        raise InvalidSplitError("participants must be nonempty names")
    if len(set(participants)) != len(participants):
        raise InvalidSplitError("participants must be unique")


class SplitStrategy(ABC):
    """Calculate each participant's share in integer minor units."""

    @abstractmethod
    def split(self, amount: int, participants: Sequence[str]) -> dict[str, int]:
        """Return shares summing exactly to amount."""


class EqualSplit(SplitStrategy):
    def split(self, amount: int, participants: Sequence[str]) -> dict[str, int]:
        _validate(amount, participants)
        quotient, remainder = divmod(amount, len(participants))
        return {name: quotient + int(i < remainder) for i, name in enumerate(participants)}


class ExactSplit(SplitStrategy):
    def __init__(self, shares: Mapping[str, int]) -> None:
        self._shares = dict(shares)

    def split(self, amount: int, participants: Sequence[str]) -> dict[str, int]:
        _validate(amount, participants)
        if set(self._shares) != set(participants):
            raise InvalidSplitError("shares must match participants")
        if (
            any(
                isinstance(v, bool) or not isinstance(v, int) or v < 0
                for v in self._shares.values()
            )
            or sum(self._shares.values()) != amount
        ):
            raise InvalidSplitError("shares must be nonnegative integers summing to amount")
        return {name: self._shares[name] for name in participants}


class PercentSplit(SplitStrategy):
    def __init__(self, percentages: Mapping[str, Decimal]) -> None:
        self._percentages = dict(percentages)

    def split(self, amount: int, participants: Sequence[str]) -> dict[str, int]:
        _validate(amount, participants)
        if set(self._percentages) != set(participants):
            raise InvalidSplitError("percentages must match participants")
        if any(
            not isinstance(p, Decimal) or not p.is_finite() or p < 0
            for p in self._percentages.values()
        ):
            raise InvalidSplitError("percentages must be nonnegative finite Decimals")
        percentages = {name: Fraction(self._percentages[name]) for name in participants}
        if sum(percentages.values()) != 100:
            raise InvalidSplitError("percentages must sum to 100")
        raw = {name: amount * percentages[name] / 100 for name in participants}
        shares = {name: int(raw[name]) for name in participants}
        # Largest fractional remainders win; stable sorting resolves ties by input order.
        order = sorted(participants, key=lambda name: raw[name] - shares[name], reverse=True)
        for name in order[: amount - sum(shares.values())]:
            shares[name] += 1
        return shares


class ExpenseManager:
    """Manage net balances; positive balances are owed money."""

    def __init__(self) -> None:
        self._balances: dict[str, int] = {}

    def add_expense(
        self, payer: str, amount: int, participants: Sequence[str], strategy: SplitStrategy
    ) -> None:
        _validate(amount, participants)
        if not payer:
            raise InvalidSplitError("payer must be a nonempty name")
        shares = strategy.split(amount, participants)
        if (
            set(shares) != set(participants)
            or any(isinstance(v, bool) or not isinstance(v, int) or v < 0 for v in shares.values())
            or sum(shares.values()) != amount
        ):
            raise InvalidSplitError("strategy returned invalid shares")
        self._balances[payer] = self._balances.get(payer, 0) + amount
        for name, share in shares.items():
            self._balances[name] = self._balances.get(name, 0) - share

    def balances(self) -> dict[str, int]:
        """Return a snapshot of all known users' net positions."""
        return self._balances.copy()

    def simplify_debts(self) -> list[tuple[str, str, int]]:
        """Return debtor, creditor, amount transfers without mutating balances."""
        debtors = [(balance, name) for name, balance in self._balances.items() if balance < 0]
        creditors = [(-balance, name) for name, balance in self._balances.items() if balance > 0]
        heapify(debtors)
        heapify(creditors)
        transfers: list[tuple[str, str, int]] = []
        while debtors and creditors:
            debt, debtor = heappop(debtors)
            credit, creditor = heappop(creditors)
            paid = min(-debt, -credit)
            transfers.append((debtor, creditor, paid))
            if debt + paid < 0:
                heappush(debtors, (debt + paid, debtor))
            if credit + paid < 0:
                heappush(creditors, (credit + paid, creditor))
        return transfers

    def settle(self, a: str, b: str, amount: int) -> None:
        """Record a payment from net debtor a to net creditor b."""
        if (
            isinstance(amount, bool)
            or not isinstance(amount, int)
            or amount <= 0
            or a == b
            or amount > -self._balances.get(a, 0)
            or amount > self._balances.get(b, 0)
        ):
            raise InvalidSettlementError("payment must not exceed either net balance")
        self._balances[a] += amount
        self._balances[b] -= amount


__all__ = [
    "EqualSplit",
    "ExactSplit",
    "ExpenseManager",
    "InvalidSettlementError",
    "InvalidSplitError",
    "PercentSplit",
    "SplitStrategy",
    "SplitwiseError",
]
