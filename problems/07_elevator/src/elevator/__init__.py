"""Elevator simulation using State, Observer and dispatch Strategy patterns."""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import Enum
from typing import Protocol


class ElevatorError(Exception):
    """Base class for domain errors."""


class InvalidFloorError(ElevatorError, ValueError):
    """A floor lies outside the building."""


class InvalidElevatorError(ElevatorError, ValueError):
    """An elevator ID is not registered."""


class InvalidDirectionError(ElevatorError, ValueError):
    """A hall call has an invalid direction."""


class Direction(Enum):
    UP = 1
    DOWN = -1


class ElevatorState(Enum):
    IDLE = "idle"
    MOVING_UP = "moving_up"
    MOVING_DOWN = "moving_down"
    DOORS_OPEN = "doors_open"


class EventType(Enum):
    ARRIVAL = "arrival"
    DOORS_OPENED = "doors_opened"
    DOORS_CLOSED = "doors_closed"


@dataclass(frozen=True)
class ElevatorEvent:
    elevator_id: int
    floor: int
    type: EventType


class ElevatorObserver(Protocol):
    def on_event(self, event: ElevatorEvent) -> None: ...


@dataclass
class Elevator:
    id: int
    current_floor: int = 0
    state: ElevatorState = ElevatorState.IDLE
    cab_calls: set[int] = field(default_factory=set)
    hall_calls: set[tuple[int, Direction]] = field(default_factory=set)
    direction: Direction | None = None

    def pending_floors(self) -> set[int]:
        return self.cab_calls | {floor for floor, _ in self.hall_calls}

    def _ahead(self, direction: Direction) -> bool:
        return any(
            (floor - self.current_floor) * direction.value > 0 for floor in self.pending_floors()
        )

    def _should_stop(self) -> bool:
        floor = self.current_floor
        if floor in self.cab_calls:
            return True
        if self.direction is None:
            return any(call_floor == floor for call_floor, _ in self.hall_calls)
        if (floor, self.direction) in self.hall_calls:
            return True
        opposite = Direction.DOWN if self.direction == Direction.UP else Direction.UP
        return (floor, opposite) in self.hall_calls and not self._ahead(self.direction)

    def _open(self) -> list[ElevatorEvent]:
        floor = self.current_floor
        self.cab_calls.discard(floor)
        if self.direction is None:
            self.hall_calls.discard((floor, Direction.UP))
            self.hall_calls.discard((floor, Direction.DOWN))
        else:
            self.hall_calls.discard((floor, self.direction))
            if not self._ahead(self.direction):
                other = Direction.DOWN if self.direction == Direction.UP else Direction.UP
                self.hall_calls.discard((floor, other))
        self.state = ElevatorState.DOORS_OPEN
        return [
            ElevatorEvent(self.id, floor, EventType.ARRIVAL),
            ElevatorEvent(self.id, floor, EventType.DOORS_OPENED),
        ]

    def step(self) -> list[ElevatorEvent]:
        if self.state == ElevatorState.DOORS_OPEN:
            if not self.pending_floors():
                self.direction = None
            self.state = ElevatorState.IDLE
            return [ElevatorEvent(self.id, self.current_floor, EventType.DOORS_CLOSED)]
        if self._should_stop():
            return self._open()
        floors = self.pending_floors()
        if not floors:
            self.direction = None
            self.state = ElevatorState.IDLE
            return []
        if self.direction is None or not self._ahead(self.direction):
            target = min(floors, key=lambda floor: (abs(floor - self.current_floor), floor))
            self.direction = Direction.UP if target > self.current_floor else Direction.DOWN
        self.current_floor += self.direction.value
        self.state = (
            ElevatorState.MOVING_UP if self.direction == Direction.UP else ElevatorState.MOVING_DOWN
        )
        return self._open() if self._should_stop() else []


class SchedulingStrategy(ABC):
    @abstractmethod
    def choose(self, elevators: list[Elevator], floor: int, direction: Direction) -> Elevator:
        """Choose a car for a hall call."""


class NearestCar(SchedulingStrategy):
    def choose(self, elevators: list[Elevator], floor: int, direction: Direction) -> Elevator:
        return min(elevators, key=lambda car: (abs(car.current_floor - floor), car.id))


class LookScheduler(SchedulingStrategy):
    """Prefer idle cars and cars able to pick up along their current sweep."""

    def choose(self, elevators: list[Elevator], floor: int, direction: Direction) -> Elevator:
        def score(car: Elevator) -> tuple[int, int, int]:
            distance = abs(car.current_floor - floor)
            compatible = (
                car.direction == direction and (floor - car.current_floor) * direction.value >= 0
            )
            available = car.direction is None or compatible
            return (0 if available else 1, distance, car.id)

        return min(elevators, key=score)


class ElevatorSystem:
    def __init__(self, num_elevators: int, num_floors: int, scheduler: SchedulingStrategy) -> None:
        if num_elevators <= 0 or num_floors <= 0:
            raise ValueError("building must have at least one elevator and floor")
        self.num_floors = num_floors
        self.scheduler = scheduler
        self.elevators = [Elevator(id=i) for i in range(num_elevators)]
        self._observers: list[ElevatorObserver] = []

    def add_observer(self, observer: ElevatorObserver) -> None:
        if observer not in self._observers:
            self._observers.append(observer)

    def remove_observer(self, observer: ElevatorObserver) -> None:
        self._observers.remove(observer)

    def _validate_floor(self, floor: int) -> None:
        if not 0 <= floor < self.num_floors:
            raise InvalidFloorError(f"invalid floor: {floor}")

    def request(self, floor: int, direction: Direction) -> int:
        self._validate_floor(floor)
        if not isinstance(direction, Direction):
            raise InvalidDirectionError(f"invalid direction: {direction}")
        if (
            floor == 0
            and direction == Direction.DOWN
            or floor == self.num_floors - 1
            and direction == Direction.UP
        ):
            raise InvalidDirectionError("direction points outside the building")
        call = (floor, direction)
        for car in self.elevators:
            if call in car.hall_calls:
                return car.id
        car = self.scheduler.choose(self.elevators, floor, direction)
        car.hall_calls.add(call)
        return car.id

    def select_floor(self, elevator_id: int, floor: int) -> None:
        self._validate_floor(floor)
        if not 0 <= elevator_id < len(self.elevators):
            raise InvalidElevatorError(f"invalid elevator: {elevator_id}")
        self.elevators[elevator_id].cab_calls.add(floor)

    def step(self) -> list[ElevatorEvent]:
        events = [event for car in self.elevators for event in car.step()]
        for event in events:
            for observer in tuple(self._observers):
                observer.on_event(event)
        return events
