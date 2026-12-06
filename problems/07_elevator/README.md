# Elevator system

## Problem

Dispatch elevator cars to hall calls and cab selections in a deterministic building simulation.

## Requirements

### Functional

- A building has one or more cars and floors numbered from zero. Hall calls carry an up or down direction; cab calls select a destination on a specific car.
- A tick advances each car by at most one floor, or closes its doors. An arrival opens the doors, which close on the following tick.
- Cars continue their current sweep while work remains ahead, deferring opposite-direction hall calls until returning or reaching the end of the sweep.
- Duplicate hall calls are coalesced; out-of-range floors, unknown cars, and directions pointing out of the building are rejected.
- Observers receive arrival, door-open and door-close events, in that order where applicable.

### Non-functional

- Use only the Python standard library, deterministic scheduling and no sleeps or background threads.
- Inject the dispatch policy and observers independently of the elevator implementation.

## Design

```mermaid
classDiagram
    ElevatorSystem o-- Elevator
    ElevatorSystem --> SchedulingStrategy
    ElevatorSystem --> ElevatorObserver
    SchedulingStrategy <|-- NearestCar
    SchedulingStrategy <|-- LookScheduler
    Elevator --> ElevatorState
    ElevatorObserver --> ElevatorEvent
    class SchedulingStrategy {
        <<abstract>>
        +choose(elevators, floor, direction) Elevator
    }
    class ElevatorObserver {
        <<protocol>>
        +on_event(event) None
    }
    class ElevatorSystem {
        +request(floor, direction) int
        +select_floor(elevator_id, floor) None
        +step() list
    }
```

```mermaid
stateDiagram-v2
    [*] --> Idle
    Idle --> MovingUp: work above
    Idle --> MovingDown: work below
    Idle --> DoorsOpen: stop at current floor
    MovingUp --> MovingDown: reverse sweep
    MovingDown --> MovingUp: reverse sweep
    MovingUp --> DoorsOpen: stop
    MovingDown --> DoorsOpen: stop
    DoorsOpen --> Idle: next tick closes doors
    MovingUp --> Idle: no work
    MovingDown --> Idle: no work
```

## Pattern(s) used and why

- **State:** the car's explicit idle, moving-up, moving-down and doors-open states determine the next tick and door cycle. Its retained direction governs the sweep across a door stop.
- **Observer:** subscribers receive immutable events without coupling the simulation to a display or logger.
- **Strategy:** `NearestCar` and `LookScheduler` are interchangeable dispatch policies; the latter prefers idle or compatible cars moving toward a call. Both break ties by car ID. Each car independently follows LOOK-style stops.

## Complexity

With E cars and P pending calls per car, dispatch is O(E) plus duplicate-call lookup; a car tick is O(P) because it scans pending destinations, so a system tick is O(E·P + events·observers). Pending calls consume O(E·P) space.

## Concurrency notes

The simulation is single-threaded. Callers must serialize requests, observer changes and ticks. Events are dispatched after all cars advance; observers should not recursively call `step()`.

## Trade-offs

Calls are assigned once, not rebalanced as cars move. Door cycles take exactly one tick and travel takes one tick per floor. Opposite-direction passengers may board at a sweep endpoint. Capacity, travel time and passenger destinations are not simulated. Observer exceptions propagate to the caller.

## Extension ideas

Add capacity and passenger tracking, dispatch reassignment, timed door dwell, and richer traffic-aware scheduling.

## Time taken

n/a: built by an agent, not timed
