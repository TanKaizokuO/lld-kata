from decimal import Decimal

import pytest

from splitwise import (
    EqualSplit,
    ExactSplit,
    ExpenseManager,
    InvalidSettlementError,
    InvalidSplitError,
    PercentSplit,
    SplitStrategy,
)


def test_equal_split_distributes_remainder_in_participant_order() -> None:
    assert EqualSplit().split(10, ["amy", "bob", "cal"]) == {"amy": 4, "bob": 3, "cal": 3}
    assert EqualSplit().split(1, ["amy", "bob"]) == {"amy": 1, "bob": 0}


def test_percent_split_uses_largest_remainder_and_stable_ties() -> None:
    strategy = PercentSplit(
        {"amy": Decimal("33.3"), "bob": Decimal("33.3"), "cal": Decimal("33.4")}
    )
    assert strategy.split(10, ["amy", "bob", "cal"]) == {"amy": 3, "bob": 3, "cal": 4}
    tie = PercentSplit({"amy": Decimal("50"), "bob": Decimal("50")})
    assert tie.split(1, ["bob", "amy"]) == {"bob": 1, "amy": 0}


def test_exact_split_and_payer_outside_participants() -> None:
    manager = ExpenseManager()
    manager.add_expense("payer", 100, ["amy", "bob"], ExactSplit({"amy": 30, "bob": 70}))
    assert manager.balances() == {"payer": 100, "amy": -30, "bob": -70}
    snapshot = manager.balances()
    snapshot["payer"] = 0
    assert manager.balances()["payer"] == 100


@pytest.mark.parametrize(
    "amount,participants", [(0, ["a"]), (-1, ["a"]), (1, []), (1, ["a", "a"]), (1, [""])]
)
def test_invalid_expense_inputs(amount: int, participants: list[str]) -> None:
    with pytest.raises(InvalidSplitError):
        EqualSplit().split(amount, participants)


@pytest.mark.parametrize(
    "strategy",
    [
        ExactSplit({"a": 1, "b": 1}),
        ExactSplit({"a": -1, "b": 4}),
        ExactSplit({"a": 3}),
        PercentSplit({"a": Decimal("40"), "b": Decimal("40")}),
        PercentSplit({"a": Decimal("-1"), "b": Decimal("101")}),
        PercentSplit({"a": Decimal("NaN"), "b": Decimal("100")}),
    ],
)
def test_invalid_splits_leave_ledger_unchanged(strategy: SplitStrategy) -> None:
    manager = ExpenseManager()
    with pytest.raises(InvalidSplitError):
        manager.add_expense("a", 3, ["a", "b"], strategy)
    assert manager.balances() == {}


def test_cycle_collapses_and_transfers_preserve_net_balances() -> None:
    manager = ExpenseManager()
    manager.add_expense("a", 100, ["b"], EqualSplit())
    manager.add_expense("b", 100, ["c"], EqualSplit())
    manager.add_expense("c", 60, ["a"], EqualSplit())
    before = manager.balances()
    transfers = manager.simplify_debts()
    assert transfers == [("c", "a", 40)]
    assert manager.balances() == before
    for debtor, creditor, amount in transfers:
        manager.settle(debtor, creditor, amount)
    assert all(balance == 0 for balance in manager.balances().values())


def test_partial_settlement_and_invalid_payments() -> None:
    manager = ExpenseManager()
    manager.add_expense("a", 100, ["b"], EqualSplit())
    manager.settle("b", "a", 40)
    assert manager.balances() == {"a": 60, "b": -60}
    for debtor, creditor, amount in [
        ("b", "a", 61),
        ("a", "b", 1),
        ("b", "b", 1),
        ("b", "a", 0),
        ("unknown", "a", 1),
    ]:
        with pytest.raises(InvalidSettlementError):
            manager.settle(debtor, creditor, amount)
    assert manager.balances() == {"a": 60, "b": -60}
