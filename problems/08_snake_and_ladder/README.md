# Snake and ladder

## Problem

Play a turn-based race across a numbered board with snakes, ladders and extensible board entities.

## Requirements

**Functional**

- Players start at square 0 and take turns rolling a six-sided die. The first to reach the final square wins.
- A player landing on an entity follows it to its destination, continuing through any chained entities.
- With exact finish enabled, an overshoot leaves the player in place and ends the turn. Otherwise, it lands on the final square.
- Reject overlapping entity starts, off-board squares, snakes that do not descend, ladders that do not ascend, and entity cycles. Invalid players, rolls and turns after a win also raise specific errors.

**Non-functional**

- Inject the die for reproducible games. Support new fixed-destination entities and turn hooks without changing the game loop.
- Use only the Python standard library for the solution.

## Design

```mermaid
classDiagram
    class Game {
        +play_turn() int
        +roll() int
        +move(position, roll) int
        +apply_board_entity(position) int
        +check_win(position) bool
    }
    class Board {
        +resolve(square) int
    }
    class BoardEntity {
        <<abstract>>
        +start int
        +destination() int
    }
    class Snake
    class Ladder
    class Dice {
        <<protocol>>
        +roll() int
    }
    class RandomDice
    Game --> Board
    Game --> Dice
    Board --> BoardEntity
    BoardEntity <|-- Snake
    BoardEntity <|-- Ladder
    Dice <|.. RandomDice
```

`Board` snapshots each entity's destination during construction, so a custom entity must return a deterministic, fixed destination. Starts are unique; destinations may overlap. The finish square cannot be an entity start, and entity destinations must be numbered squares (1 through the finish). For example, the tests define a `Portal` subclass of `BoardEntity` that jumps to a fixed square in either direction; it participates in chains and cycle validation just like a snake or ladder.

## Pattern(s) used and why

**Template Method:** `Game.play_turn` owns the turn sequence while `roll`, `move`, `apply_board_entity`, and `check_win` are overridable hooks. Exact-finish overshoots skip entity application because no landing occurred. The `Dice` protocol allows scripted rolls without coupling the game to randomness.

## Complexity

For E entities, board construction takes O(E) time and space, including cycle detection. Resolving a turn takes O(k) time for a chain of k entities and O(1) additional space; the remaining turn work is O(1). Player positions take O(P) space for P players.

## Concurrency notes

Games are deliberately single-threaded. Callers sharing a game must serialize turns and reads; no locks are provided. Separate game instances can be played independently.

## Trade-offs

Entity destinations are fixed at board construction, enabling complete cycle validation and predictable play, but excluding stateful or random entities. Each start has at most one entity. The die interface specifies values 1–6 rather than supporting arbitrary dice sizes.

## Extension ideas

Add configurable dice sizes, event notifications, or save/load support. Dynamic entities would need a different cycle and state model.

## Time taken

n/a: built by an agent, not timed
