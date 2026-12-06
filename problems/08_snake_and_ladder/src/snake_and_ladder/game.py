"""Template Method: Game.play_turn orchestrates overridable turn hooks."""

from abc import ABC, abstractmethod
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from random import randint
from types import MappingProxyType
from typing import Protocol


class InvalidBoardError(ValueError):
    """The board contains an invalid entity or a cycle."""


class InvalidGameError(ValueError):
    """The game has invalid players or options."""


class InvalidRollError(ValueError):
    """A die returned a value outside its allowed range."""


class GameFinishedError(RuntimeError):
    """A turn was requested after the game ended."""


class BoardEntity(ABC):
    """A deterministic, fixed jump starting at ``start``."""

    start: int

    @abstractmethod
    def destination(self) -> int:
        """Return the square reached when landing on this entity."""


@dataclass(frozen=True)
class Snake(BoardEntity):
    start: int
    end: int

    def destination(self) -> int:
        return self.end


@dataclass(frozen=True)
class Ladder(BoardEntity):
    start: int
    end: int

    def destination(self) -> int:
        return self.end


class Board:
    """A validated board; chained entities are resolved until a free square."""

    def __init__(self, end: int, entities: Iterable[BoardEntity] = ()) -> None:
        if end < 2:
            raise InvalidBoardError("board end must be at least 2")
        self.end = end
        destinations: dict[int, int] = {}
        for entity in entities:
            start = entity.start
            destination = entity.destination()
            if not 1 <= start < end or not 1 <= destination <= end:
                raise InvalidBoardError(
                    "entity squares must be on the board; finish cannot start one"
                )
            if start in destinations:
                raise InvalidBoardError("entities cannot share a starting square")
            if isinstance(entity, Snake) and destination >= start:
                raise InvalidBoardError("a snake must descend")
            if isinstance(entity, Ladder) and destination <= start:
                raise InvalidBoardError("a ladder must ascend")
            destinations[start] = destination

        # Each square has at most one outgoing edge. Mark completed paths so that
        # validating all of them remains linear even when many paths converge.
        complete: set[int] = set()
        for start in destinations:
            path: set[int] = set()
            square = start
            while square in destinations and square not in complete:
                if square in path:
                    raise InvalidBoardError("entity chain contains a cycle")
                path.add(square)
                square = destinations[square]
            complete.update(path)
        self._destinations = destinations

    def resolve(self, square: int) -> int:
        """Apply every entity encountered, including chains."""
        if not 0 <= square <= self.end:
            raise InvalidBoardError("square is outside the board")
        while square in self._destinations:
            square = self._destinations[square]
        return square


class Dice(Protocol):
    def roll(self) -> int:
        """Return a die roll between 1 and 6 inclusive."""
        ...


class RandomDice:
    def roll(self) -> int:
        return randint(1, 6)


class Game:
    """Play a round-robin game, starting each player at square zero."""

    def __init__(
        self,
        players: Sequence[str],
        board: Board,
        dice: Dice,
        *,
        exact_finish: bool = True,
    ) -> None:
        if (
            not players
            or any(not player for player in players)
            or len(set(players)) != len(players)
        ):
            raise InvalidGameError("players must be nonempty and unique")
        self.players = tuple(players)
        self.board = board
        self.dice = dice
        self.exact_finish = exact_finish
        self._positions = dict.fromkeys(self.players, 0)
        self._positions_view = MappingProxyType(self._positions)
        self._turn = 0
        self.winner: str | None = None

    @property
    def positions(self) -> Mapping[str, int]:
        return self._positions_view

    @property
    def current_player(self) -> str:
        return self.players[self._turn]

    def play_turn(self) -> int:
        """Run the template: roll, move, apply an entity, then check for a win."""
        if self.winner is not None:
            raise GameFinishedError("game is already finished")
        player = self.current_player
        roll = self.roll()
        if not 1 <= roll <= 6:
            raise InvalidRollError("die roll must be between 1 and 6")
        previous = self._positions[player]
        position = self.move(previous, roll)
        # An exact-finish overshoot forfeits the move, not another entity effect.
        if not (self.exact_finish and previous + roll > self.board.end):
            position = self.apply_board_entity(position)
        self._positions[player] = position
        if self.check_win(position):
            self.winner = player
        else:
            self._turn = (self._turn + 1) % len(self.players)
        return position

    def roll(self) -> int:
        return self.dice.roll()

    def move(self, position: int, roll: int) -> int:
        target = position + roll
        if target > self.board.end:
            return position if self.exact_finish else self.board.end
        return target

    def apply_board_entity(self, position: int) -> int:
        return self.board.resolve(position)

    def check_win(self, position: int) -> bool:
        return position == self.board.end
