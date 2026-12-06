import pytest

from elevator import (
    Direction,
    Elevator,
    ElevatorState,
    ElevatorSystem,
    EventType,
    InvalidDirectionError,
    InvalidElevatorError,
    InvalidFloorError,
    LookScheduler,
    NearestCar,
)


def state_of(elevator: Elevator) -> ElevatorState:
    return elevator.state


def test_nearest_and_direction_aware_dispatch() -> None:
    system = ElevatorSystem(2, 10, NearestCar())
    system.elevators[0].current_floor = 2
    system.elevators[1].current_floor = 7
    assert system.request(6, Direction.DOWN) == 1
    assert system.request(6, Direction.DOWN) == 1
    assert len(system.elevators[1].hall_calls) == 1

    system.scheduler = LookScheduler()
    system.elevators[0].direction = Direction.UP
    system.elevators[1].direction = Direction.DOWN
    assert system.request(5, Direction.UP) == 0


def test_sweep_defers_opposite_hall_call_until_return() -> None:
    system = ElevatorSystem(1, 8, LookScheduler())
    system.select_floor(0, 6)
    system.request(3, Direction.DOWN)
    arrivals: list[int] = []
    for _ in range(20):
        arrivals.extend(event.floor for event in system.step() if event.type == EventType.ARRIVAL)
    assert arrivals == [6, 3]
    assert state_of(system.elevators[0]) == ElevatorState.IDLE


def test_door_cycle_and_observer_events() -> None:
    class Recorder:
        def __init__(self) -> None:
            self.events: list[object] = []

        def on_event(self, event: object) -> None:
            self.events.append(event)

    system = ElevatorSystem(1, 4, NearestCar())
    observer = Recorder()
    system.add_observer(observer)
    system.select_floor(0, 1)
    opened = system.step()
    assert [event.type for event in opened] == [EventType.ARRIVAL, EventType.DOORS_OPENED]
    assert state_of(system.elevators[0]) == ElevatorState.DOORS_OPEN
    closed = system.step()
    assert [event.type for event in closed] == [EventType.DOORS_CLOSED]
    assert observer.events == opened + closed
    assert state_of(system.elevators[0]) == ElevatorState.IDLE
    system.remove_observer(observer)
    system.select_floor(0, 2)
    system.step()
    assert observer.events == opened + closed


def test_current_floor_and_invalid_requests() -> None:
    system = ElevatorSystem(1, 4, NearestCar())
    system.select_floor(0, 0)
    assert [event.type for event in system.step()] == [
        EventType.ARRIVAL,
        EventType.DOORS_OPENED,
    ]
    with pytest.raises(InvalidFloorError):
        system.request(4, Direction.DOWN)
    with pytest.raises(InvalidFloorError):
        system.select_floor(0, -1)
    with pytest.raises(InvalidElevatorError):
        system.select_floor(1, 0)
    with pytest.raises(InvalidDirectionError):
        system.request(0, Direction.DOWN)
    with pytest.raises(InvalidDirectionError):
        system.request(2, "up")  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        ElevatorSystem(0, 4, NearestCar())
