"""Parking lot using Factory for entities and Strategy for allocation and pricing."""

from abc import ABC, abstractmethod
from collections.abc import Sequence
from dataclasses import dataclass
from enum import IntEnum
from math import ceil, isfinite
from threading import Lock
from time import monotonic
from typing import Protocol
from uuid import uuid4


class ParkingError(Exception):
    """Base class for parking domain errors."""


class LotFullError(ParkingError):
    """No suitable spot is available."""


class UnknownTicketError(ParkingError):
    """The ticket is not currently active."""


class AlreadyParkedError(ParkingError):
    """The vehicle already has an active ticket."""


class InvalidConfigurationError(ParkingError, ValueError):
    """The lot or pricing configuration is invalid."""


class InvalidTimeError(ParkingError, ValueError):
    """The clock returned an invalid or decreasing time."""


class Size(IntEnum):
    MOTORCYCLE = 1
    COMPACT = 2
    LARGE = 3


@dataclass(frozen=True)
class Vehicle:
    plate: str
    size: Size

    def __post_init__(self) -> None:
        if not self.plate or not isinstance(self.size, Size):
            raise InvalidConfigurationError("vehicle needs a plate and a valid size")


@dataclass(frozen=True)
class Spot:
    spot_id: str
    size: Size

    def __post_init__(self) -> None:
        if not self.spot_id or not isinstance(self.size, Size):
            raise InvalidConfigurationError("spot needs an id and a valid size")


@dataclass(frozen=True)
class Level:
    level_id: str
    spots: tuple[Spot, ...]

    def __post_init__(self) -> None:
        if not self.level_id:
            raise InvalidConfigurationError("level needs an id")
        object.__setattr__(self, "spots", tuple(self.spots))


class VehicleFactory:
    def create(self, plate: str, size: Size) -> Vehicle:
        return Vehicle(plate, size)


class SpotFactory:
    def create(self, spot_id: str, size: Size) -> Spot:
        return Spot(spot_id, size)


@dataclass(frozen=True)
class Ticket:
    ticket_id: str
    vehicle: Vehicle
    level_id: str
    spot: Spot
    entered_at: float


@dataclass(frozen=True)
class Receipt:
    ticket_id: str
    fee: int
    exited_at: float


class Clock(Protocol):
    def now(self) -> float:
        """Return elapsed seconds on a monotonic clock."""
        ...


class MonotonicClock:
    def now(self) -> float:
        return monotonic()


class AllocationStrategy(ABC):
    @abstractmethod
    def choose(
        self, vehicle: Vehicle, available: Sequence[tuple[Level, Spot]]
    ) -> tuple[Level, Spot]:
        """Choose from compatible, unoccupied spots, or raise LotFullError."""


class NearestFirst(AllocationStrategy):
    """Choose the first compatible spot in configured level/spot order."""

    def choose(
        self, vehicle: Vehicle, available: Sequence[tuple[Level, Spot]]
    ) -> tuple[Level, Spot]:
        if not available:
            raise LotFullError("no suitable spot available")
        return available[0]


class BestFit(AllocationStrategy):
    """Preserve larger spots, breaking ties by configured order."""

    def choose(
        self, vehicle: Vehicle, available: Sequence[tuple[Level, Spot]]
    ) -> tuple[Level, Spot]:
        if not available:
            raise LotFullError("no suitable spot available")
        return min(available, key=lambda item: item[1].size)


class PricingStrategy(ABC):
    @abstractmethod
    def fee(self, duration_s: float) -> int:
        """Return the charge in integer minor currency units."""


def _hours(duration_s: float) -> int:
    if not isfinite(duration_s) or duration_s < 0:
        raise InvalidTimeError("duration must be finite and nonnegative")
    return ceil(duration_s / 3600)


class HourlyPricing(PricingStrategy):
    def __init__(self, rate: int) -> None:
        if rate < 0:
            raise InvalidConfigurationError("rate must be nonnegative")
        self.rate = rate

    def fee(self, duration_s: float) -> int:
        return _hours(duration_s) * self.rate


class FlatPlusHourlyPricing(PricingStrategy):
    def __init__(self, flat_fee: int, hourly_rate: int) -> None:
        if flat_fee < 0 or hourly_rate < 0:
            raise InvalidConfigurationError("fees must be nonnegative")
        self.flat_fee = flat_fee
        self.hourly_rate = hourly_rate

    def fee(self, duration_s: float) -> int:
        return self.flat_fee + _hours(duration_s) * self.hourly_rate


class ParkingLot:
    def __init__(
        self,
        levels: Sequence[Level],
        allocation: AllocationStrategy,
        pricing: PricingStrategy,
        clock: Clock | None = None,
    ) -> None:
        self._levels = tuple(levels)
        level_ids = [level.level_id for level in self._levels]
        spot_ids = [spot.spot_id for level in self._levels for spot in level.spots]
        if len(level_ids) != len(set(level_ids)) or len(spot_ids) != len(set(spot_ids)):
            raise InvalidConfigurationError("level and spot ids must be unique")
        self._allocation = allocation
        self._pricing = pricing
        self._clock = clock if clock is not None else MonotonicClock()
        self._lock = Lock()
        self._tickets: dict[str, Ticket] = {}
        self._occupied: set[str] = set()
        self._plates: set[str] = set()

    def park(self, vehicle: Vehicle) -> Ticket:
        with self._lock:
            if vehicle.plate in self._plates:
                raise AlreadyParkedError(vehicle.plate)
            available = [
                (level, spot)
                for level in self._levels
                for spot in level.spots
                if spot.spot_id not in self._occupied and spot.size >= vehicle.size
            ]
            level, spot = self._allocation.choose(vehicle, available)
            if (level, spot) not in available:
                raise InvalidConfigurationError("allocation selected an unavailable spot")
            entered_at = self._clock.now()
            if not isfinite(entered_at):
                raise InvalidTimeError("clock must return a finite time")
            ticket = Ticket(str(uuid4()), vehicle, level.level_id, spot, entered_at)
            self._tickets[ticket.ticket_id] = ticket
            self._occupied.add(spot.spot_id)
            self._plates.add(vehicle.plate)
            return ticket

    def unpark(self, ticket_id: str) -> Receipt:
        with self._lock:
            ticket = self._tickets.get(ticket_id)
            if ticket is None:
                raise UnknownTicketError(ticket_id)
            exited_at = self._clock.now()
            duration = exited_at - ticket.entered_at
            if not isfinite(duration) or duration < 0:
                raise InvalidTimeError("exit time must be finite and not precede entry")
            fee = self._pricing.fee(duration)
            receipt = Receipt(ticket_id, fee, exited_at)
            del self._tickets[ticket_id]
            self._occupied.remove(ticket.spot.spot_id)
            self._plates.remove(ticket.vehicle.plate)
            return receipt


__all__ = [
    "AllocationStrategy",
    "AlreadyParkedError",
    "BestFit",
    "Clock",
    "FlatPlusHourlyPricing",
    "HourlyPricing",
    "InvalidConfigurationError",
    "InvalidTimeError",
    "Level",
    "LotFullError",
    "MonotonicClock",
    "NearestFirst",
    "ParkingError",
    "ParkingLot",
    "PricingStrategy",
    "Receipt",
    "Size",
    "Spot",
    "SpotFactory",
    "Ticket",
    "UnknownTicketError",
    "Vehicle",
    "VehicleFactory",
]
