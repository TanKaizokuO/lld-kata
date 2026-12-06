from concurrent.futures import ThreadPoolExecutor

import pytest

from parking_lot import (
    AlreadyParkedError,
    BestFit,
    FlatPlusHourlyPricing,
    HourlyPricing,
    InvalidConfigurationError,
    InvalidTimeError,
    Level,
    LotFullError,
    NearestFirst,
    ParkingLot,
    Size,
    Spot,
    SpotFactory,
    UnknownTicketError,
    Vehicle,
    VehicleFactory,
)


class FakeClock:
    def __init__(self) -> None:
        self.value = 0.0

    def now(self) -> float:
        return self.value


def test_park_and_unpark_reuses_spot_and_invalidates_ticket() -> None:
    clock = FakeClock()
    spot = SpotFactory().create("A", Size.COMPACT)
    lot = ParkingLot([Level("1", (spot,))], NearestFirst(), HourlyPricing(125), clock)
    car = VehicleFactory().create("CAR", Size.COMPACT)

    ticket = lot.park(car)
    clock.value = 3601
    receipt = lot.unpark(ticket.ticket_id)

    assert ticket.spot == spot
    assert receipt.fee == 250
    assert receipt.ticket_id == ticket.ticket_id
    with pytest.raises(UnknownTicketError):
        lot.unpark(ticket.ticket_id)
    assert lot.park(car).spot == spot


def test_allocation_strategies_and_vehicle_size() -> None:
    levels = [Level("1", (Spot("large", Size.LARGE), Spot("compact", Size.COMPACT)))]
    car = Vehicle("car", Size.COMPACT)
    near = ParkingLot(levels, NearestFirst(), HourlyPricing(1), FakeClock())
    best = ParkingLot(levels, BestFit(), HourlyPricing(1), FakeClock())

    assert near.park(car).spot.spot_id == "large"
    assert best.park(car).spot.spot_id == "compact"
    with pytest.raises(LotFullError):
        near.park(Vehicle("truck", Size.LARGE))
    assert near.park(Vehicle("bike", Size.MOTORCYCLE)).spot.spot_id == "compact"
    with pytest.raises(LotFullError):
        near.park(Vehicle("another", Size.MOTORCYCLE))


def test_fee_boundaries_and_validation() -> None:
    hourly = HourlyPricing(100)
    flat = FlatPlusHourlyPricing(75, 100)

    assert [hourly.fee(t) for t in (0, 0.1, 3600, 3600.1)] == [0, 100, 100, 200]
    assert [flat.fee(t) for t in (0, 3600, 3601)] == [75, 175, 275]
    with pytest.raises(InvalidTimeError):
        hourly.fee(-1)
    with pytest.raises(InvalidTimeError):
        flat.fee(float("nan"))
    with pytest.raises(InvalidConfigurationError):
        HourlyPricing(-1)
    with pytest.raises(InvalidConfigurationError):
        FlatPlusHourlyPricing(-1, 1)


def test_errors_leave_active_ticket_unchanged() -> None:
    clock = FakeClock()
    lot = ParkingLot([Level("1", (Spot("a", Size.LARGE),))], BestFit(), HourlyPricing(10), clock)
    ticket = lot.park(Vehicle("car", Size.COMPACT))

    with pytest.raises(AlreadyParkedError):
        lot.park(Vehicle("car", Size.MOTORCYCLE))
    with pytest.raises(UnknownTicketError):
        lot.unpark("missing")
    clock.value = -1
    with pytest.raises(InvalidTimeError):
        lot.unpark(ticket.ticket_id)
    clock.value = 1
    assert lot.unpark(ticket.ticket_id).fee == 10


def test_duplicate_configuration_is_rejected() -> None:
    spot = Spot("same", Size.COMPACT)
    with pytest.raises(InvalidConfigurationError):
        ParkingLot([Level("1", (spot, spot))], NearestFirst(), HourlyPricing(0))
    with pytest.raises(InvalidConfigurationError):
        ParkingLot([Level("1", ()), Level("1", ())], NearestFirst(), HourlyPricing(0))


def test_concurrent_parking_never_double_allocates() -> None:
    spots = tuple(Spot(str(i), Size.COMPACT) for i in range(8))
    lot = ParkingLot([Level("1", spots)], NearestFirst(), HourlyPricing(1), FakeClock())

    def attempt(index: int) -> str | None:
        try:
            return lot.park(Vehicle(str(index), Size.COMPACT)).spot.spot_id
        except LotFullError:
            return None

    with ThreadPoolExecutor(max_workers=32) as executor:
        results = list(executor.map(attempt, range(64)))

    allocated = [result for result in results if result is not None]
    assert len(allocated) == len(spots)
    assert len(set(allocated)) == len(spots)
