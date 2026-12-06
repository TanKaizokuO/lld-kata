"""Behavioral tests for the Template Method snake and ladder game."""

from dataclasses import dataclass

import pytest

from snake_and_ladder import (
    Board,
    BoardEntity,
    Game,
    GameFinishedError,
    InvalidBoardError,
    InvalidGameError,
    InvalidRollError,
    Ladder,
    Snake,
)


class ScriptedDice:
    def __init__(self, *rolls: int) -> None:
        self._rolls = iter(rolls)

    def roll(self) -> int:
        return next(self._rolls)


@dataclass(frozen=True)
class Portal(BoardEntity):
    start: int
    end: int

    def destination(self) -> int:
        return self.end


def test_multiplayer_chained_entities_and_winner() -> None:
    board = Board(20, [Ladder(2, 8), Snake(8, 5), Ladder(9, 19)])
    game = Game(["Ada", "Lin"], board, ScriptedDice(2, 4, 4, 1))

    assert game.play_turn() == 5
    assert game.play_turn() == 4
    assert game.play_turn() == 19
    assert game.play_turn() == 5
    assert game.current_player == "Ada"
    assert game.winner is None


def test_win_and_finished_game() -> None:
    game = Game(["Ada", "Lin"], Board(7), ScriptedDice(6, 2, 1))

    game.play_turn()
    game.play_turn()
    assert game.play_turn() == 7
    assert game.winner == "Ada"
    assert game.positions == {"Ada": 7, "Lin": 2}
    with pytest.raises(GameFinishedError):
        game.play_turn()


def test_exact_finish_overshoot_skips_turn() -> None:
    game = Game(["Ada", "Lin"], Board(10), ScriptedDice(6, 1, 5, 1, 4))

    assert [game.play_turn() for _ in range(5)] == [6, 1, 6, 2, 10]
    assert game.winner == "Ada"


def test_non_exact_finish_clamps_to_end() -> None:
    game = Game(["Ada"], Board(10), ScriptedDice(6, 6), exact_finish=False)

    assert game.play_turn() == 6
    assert game.play_turn() == 10
    assert game.winner == "Ada"


def test_third_entity_can_participate_in_chains() -> None:
    board = Board(15, [Ladder(2, 7), Portal(7, 10), Snake(10, 4)])
    game = Game(["Ada"], board, ScriptedDice(2))

    assert game.play_turn() == 4


@pytest.mark.parametrize(
    "end,entities",
    [
        (1, []),
        (10, [Snake(5, 2), Ladder(5, 9)]),
        (10, [Ladder(2, 7), Snake(7, 2)]),
        (10, [Portal(3, 3)]),
        (10, [Ladder(0, 2)]),
        (10, [Snake(10, 2)]),
        (10, [Ladder(2, 11)]),
        (10, [Snake(3, 0)]),
        (10, [Snake(2, 5)]),
        (10, [Ladder(5, 2)]),
    ],
)
def test_invalid_boards(end: int, entities: list[BoardEntity]) -> None:
    with pytest.raises(InvalidBoardError):
        Board(end, entities)


@pytest.mark.parametrize("players", [[], [""], ["Ada", "Ada"]])
def test_invalid_players(players: list[str]) -> None:
    with pytest.raises(InvalidGameError):
        Game(players, Board(10), ScriptedDice(1))


@pytest.mark.parametrize("roll", [0, 7])
def test_invalid_roll_does_not_advance_turn(roll: int) -> None:
    game = Game(["Ada", "Lin"], Board(10), ScriptedDice(roll, 1))

    with pytest.raises(InvalidRollError):
        game.play_turn()
    assert game.current_player == "Ada"
    assert game.positions["Ada"] == 0
    assert game.play_turn() == 1


def test_turn_hooks_are_called_in_order() -> None:
    class RecordingGame(Game):
        def __init__(self) -> None:
            super().__init__(["Ada"], Board(10, [Ladder(2, 9)]), ScriptedDice(2))
            self.events: list[str] = []

        def roll(self) -> int:
            self.events.append("roll")
            return super().roll()

        def move(self, position: int, roll: int) -> int:
            self.events.append("move")
            return super().move(position, roll)

        def apply_board_entity(self, position: int) -> int:
            self.events.append("entity")
            return super().apply_board_entity(position)

        def check_win(self, position: int) -> bool:
            self.events.append("win")
            return super().check_win(position)

    game = RecordingGame()
    assert game.play_turn() == 9
    assert game.events == ["roll", "move", "entity", "win"]


def test_board_rejects_outside_square() -> None:
    with pytest.raises(InvalidBoardError):
        Board(10).resolve(11)
