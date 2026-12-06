from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest

from bookmyshow import (
    Available,
    BookingService,
    HoldExpired,
    InvalidRequest,
    InvalidTransition,
    Screen,
    Seat,
    SeatStatus,
    SeatUnavailable,
    Show,
    Theatre,
    UnknownHold,
    UnknownSeat,
    UnknownShow,
)


class FakeClock:
    def __init__(self) -> None:
        self.now = 100.0

    def __call__(self) -> float:
        return self.now


def make_service(clock: FakeClock | None = None) -> BookingService:
    screen = Screen("screen", ("A1", "A2", "A3"))
    return BookingService([Show("show", screen)], clock or FakeClock())


def test_hold_confirm_and_release() -> None:
    service = make_service()
    held = service.hold("show", ["A2", "A1"], "alice", 10)
    assert held.seat_ids == ("A1", "A2")
    assert held.user_id == "alice"
    assert service.available_seats("show") == ("A3",)

    service.confirm(held.id)
    with pytest.raises(InvalidTransition):
        service.release(held.id)
    assert service.available_seats("show") == ("A3",)

    other = service.hold("show", ["A3"], "bob", 10)
    service.release(other.id)
    assert service.available_seats("show") == ("A3",)
    with pytest.raises(InvalidTransition):
        service.confirm(other.id)


def test_expiration_boundary_and_old_hold_cannot_affect_new_owner() -> None:
    clock = FakeClock()
    service = make_service(clock)
    old = service.hold("show", ["A1", "A2"], "alice", 5)
    clock.now = 104.999
    assert service.available_seats("show") == ("A3",)
    clock.now = 105.0
    replacement = service.hold("show", ["A1", "A2"], "bob", 10)
    with pytest.raises(HoldExpired):
        service.confirm(old.id)
    with pytest.raises(HoldExpired):
        service.release(old.id)
    service.confirm(replacement.id)
    assert service.available_seats("show") == ("A3",)


def test_hold_is_atomic_on_unavailable_or_unknown_seats() -> None:
    service = make_service()
    service.hold("show", ["A2"], "alice", 10)
    with pytest.raises(SeatUnavailable):
        service.hold("show", ["A1", "A2"], "bob", 10)
    with pytest.raises(UnknownSeat):
        service.hold("show", ["A1", "missing"], "bob", 10)
    assert service.available_seats("show") == ("A1", "A3")


@pytest.mark.parametrize(
    "seats,user,ttl",
    [
        ([], "alice", 1.0),
        (["A1", "A1"], "alice", 1.0),
        (["A1"], "", 1.0),
        (["A1"], "alice", 0.0),
        (["A1"], "alice", -1.0),
        (["A1"], "alice", float("inf")),
        (["A1"], "alice", float("nan")),
    ],
)
def test_invalid_hold_request(seats: list[str], user: str, ttl: float) -> None:
    service = make_service()
    with pytest.raises(InvalidRequest):
        service.hold("show", seats, user, ttl)
    assert service.available_seats("show") == ("A1", "A2", "A3")


def test_domain_errors_and_seat_transitions() -> None:
    service = make_service()
    with pytest.raises(UnknownShow):
        service.available_seats("missing")
    with pytest.raises(UnknownHold):
        service.confirm("missing")
    seat = Seat("A1")
    with pytest.raises(InvalidTransition):
        seat.confirm("hold")
    seat.hold("hold", 10)
    with pytest.raises(InvalidTransition):
        seat.release("someone-else")
    seat.confirm("hold")
    assert seat.status is SeatStatus.BOOKED
    with pytest.raises(InvalidTransition):
        seat.hold("new", 20)
    with pytest.raises(InvalidTransition):
        Available().release("hold")


def test_validation_and_independent_shows() -> None:
    with pytest.raises(InvalidRequest):
        Screen("screen", ("A1", "A1"))
    screen = Screen("screen", ("A1",))
    with pytest.raises(InvalidRequest):
        Theatre("theatre", (screen, screen))
    with pytest.raises(InvalidRequest):
        BookingService([Show("same", screen), Show("same", screen)])
    service = BookingService([Show("one", screen), Show("two", screen)], FakeClock())
    service.confirm(service.hold("one", ["A1"], "alice", 10).id)
    assert service.available_seats("two") == ("A1",)


def test_many_threads_race_for_one_seat() -> None:
    service = make_service()
    contenders = 24
    barrier = Barrier(contenders)

    def attempt(index: int) -> bool:
        barrier.wait(timeout=5)
        try:
            service.hold("show", ["A1"], str(index), 10)
        except SeatUnavailable:
            return False
        return True

    with ThreadPoolExecutor(max_workers=contenders) as executor:
        results = list(executor.map(attempt, range(contenders)))
    assert sum(results) == 1
    assert service.available_seats("show") == ("A2", "A3")


def test_overlapping_multi_seat_holds_do_not_deadlock() -> None:
    service = make_service()
    barrier = Barrier(2)

    def attempt(seats: list[str]) -> bool:
        barrier.wait(timeout=5)
        try:
            service.hold("show", seats, "user", 10)
        except SeatUnavailable:
            return False
        return True

    with ThreadPoolExecutor(max_workers=2) as executor:
        first = executor.submit(attempt, ["A1", "A2"])
        second = executor.submit(attempt, ["A2", "A1"])
        results = (first.result(timeout=5), second.result(timeout=5))
    assert sum(results) == 1
    assert service.available_seats("show") == ("A3",)
