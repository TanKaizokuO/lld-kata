"""State pattern: each seat delegates legal lifecycle transitions to its state."""

from __future__ import annotations

import math
import time
from abc import ABC, abstractmethod
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from enum import Enum
from threading import Lock
from uuid import uuid4


class BookingError(Exception):
    """Base class for booking domain errors."""


class UnknownShow(BookingError):
    pass


class UnknownSeat(BookingError):
    pass


class UnknownHold(BookingError):
    pass


class SeatUnavailable(BookingError):
    pass


class InvalidTransition(BookingError):
    pass


class HoldExpired(InvalidTransition):
    pass


class InvalidRequest(BookingError):
    pass


class SeatStatus(Enum):
    AVAILABLE = "available"
    HELD = "held"
    BOOKED = "booked"


class SeatState(ABC):
    """A state allows only its own outgoing transitions."""

    @property
    @abstractmethod
    def status(self) -> SeatStatus:
        raise NotImplementedError

    def hold(self, hold_id: str, expires_at: float) -> SeatState:
        raise InvalidTransition("only available seats can be held")

    def confirm(self, hold_id: str) -> SeatState:
        raise InvalidTransition("only held seats can be confirmed")

    def release(self, hold_id: str) -> SeatState:
        raise InvalidTransition("only held seats can be released")


class Available(SeatState):
    @property
    def status(self) -> SeatStatus:
        return SeatStatus.AVAILABLE

    def hold(self, hold_id: str, expires_at: float) -> SeatState:
        return Held(hold_id, expires_at)


@dataclass(frozen=True)
class Held(SeatState):
    hold_id: str
    expires_at: float

    @property
    def status(self) -> SeatStatus:
        return SeatStatus.HELD

    def confirm(self, hold_id: str) -> SeatState:
        if self.hold_id != hold_id:
            raise InvalidTransition("hold does not own this seat")
        return Booked()

    def release(self, hold_id: str) -> SeatState:
        if self.hold_id != hold_id:
            raise InvalidTransition("hold does not own this seat")
        return Available()


class Booked(SeatState):
    @property
    def status(self) -> SeatStatus:
        return SeatStatus.BOOKED


@dataclass
class Seat:
    id: str
    _state: SeatState = field(default_factory=Available, init=False, repr=False)

    @property
    def status(self) -> SeatStatus:
        return self._state.status

    def hold(self, hold_id: str, expires_at: float) -> None:
        self._state = self._state.hold(hold_id, expires_at)

    def confirm(self, hold_id: str) -> None:
        self._state = self._state.confirm(hold_id)

    def release(self, hold_id: str) -> None:
        self._state = self._state.release(hold_id)


@dataclass(frozen=True)
class Screen:
    id: str
    seat_ids: tuple[str, ...]

    def __post_init__(self) -> None:
        if not self.id or not self.seat_ids or any(not seat for seat in self.seat_ids):
            raise InvalidRequest("screen and seat IDs must be non-empty")
        if len(set(self.seat_ids)) != len(self.seat_ids):
            raise InvalidRequest("duplicate seat ID")


@dataclass(frozen=True)
class Theatre:
    id: str
    screens: tuple[Screen, ...]

    def __post_init__(self) -> None:
        if not self.id or len({screen.id for screen in self.screens}) != len(self.screens):
            raise InvalidRequest("invalid theatre or duplicate screen ID")


@dataclass(frozen=True)
class Hold:
    id: str
    show_id: str
    seat_ids: tuple[str, ...]
    user_id: str
    expires_at: float


class Show:
    def __init__(self, id: str, screen: Screen) -> None:
        if not id:
            raise InvalidRequest("show ID must be non-empty")
        self.id = id
        self.screen = screen
        self._seats = {seat_id: Seat(seat_id) for seat_id in screen.seat_ids}
        self._lock = Lock()


class BookingService:
    """In-memory bookings; all seat operations for a show share one lock."""

    def __init__(self, shows: Iterable[Show], clock: Callable[[], float] = time.monotonic) -> None:
        self._shows: dict[str, Show] = {}
        for show in shows:
            if show.id in self._shows:
                raise InvalidRequest("duplicate show ID")
            self._shows[show.id] = show
        self._clock = clock
        self._holds: dict[str, Hold] = {}
        self._holds_lock = Lock()

    def _show(self, show_id: str) -> Show:
        try:
            return self._shows[show_id]
        except KeyError as exc:
            raise UnknownShow(show_id) from exc

    def _get_hold(self, hold_id: str) -> Hold:
        with self._holds_lock:
            try:
                return self._holds[hold_id]
            except KeyError as exc:
                raise UnknownHold(hold_id) from exc

    @staticmethod
    def _expire(show: Show, now: float) -> None:
        for seat in show._seats.values():
            state = seat._state
            if isinstance(state, Held) and state.expires_at <= now:
                seat.release(state.hold_id)

    def hold(self, show_id: str, seat_ids: Iterable[str], user_id: str, ttl: float) -> Hold:
        requested = tuple(seat_ids)
        if (
            not requested
            or len(set(requested)) != len(requested)
            or not user_id
            or not math.isfinite(ttl)
            or ttl <= 0
        ):
            raise InvalidRequest("select unique seats, a user, and a positive finite TTL")
        show = self._show(show_id)
        with show._lock:
            now = self._clock()
            expires_at = now + ttl
            if not math.isfinite(expires_at) or expires_at <= now:
                raise InvalidRequest("TTL cannot be represented by the clock")
            self._expire(show, now)
            ordered = tuple(sorted(requested))
            if any(seat_id not in show._seats for seat_id in ordered):
                raise UnknownSeat("unknown seat in request")
            if any(show._seats[seat_id].status is not SeatStatus.AVAILABLE for seat_id in ordered):
                raise SeatUnavailable("one or more seats are unavailable")
            hold = Hold(uuid4().hex, show.id, ordered, user_id, expires_at)
            for seat_id in ordered:
                show._seats[seat_id].hold(hold.id, expires_at)
            with self._holds_lock:
                self._holds[hold.id] = hold
            return hold

    def confirm(self, hold_id: str) -> None:
        self._finish(hold_id, confirm=True)

    def release(self, hold_id: str) -> None:
        self._finish(hold_id, confirm=False)

    def _finish(self, hold_id: str, *, confirm: bool) -> None:
        hold = self._get_hold(hold_id)
        show = self._show(hold.show_id)
        with show._lock:
            now = self._clock()
            self._expire(show, now)
            if now >= hold.expires_at:
                raise HoldExpired(hold.id)
            seats = [show._seats[seat_id] for seat_id in hold.seat_ids]
            if any(
                not isinstance(seat._state, Held) or seat._state.hold_id != hold.id
                for seat in seats
            ):
                raise InvalidTransition("hold is no longer active")
            for seat in seats:
                if confirm:
                    seat.confirm(hold.id)
                else:
                    seat.release(hold.id)

    def available_seats(self, show_id: str) -> tuple[str, ...]:
        show = self._show(show_id)
        with show._lock:
            self._expire(show, self._clock())
            return tuple(
                sorted(
                    seat.id for seat in show._seats.values() if seat.status is SeatStatus.AVAILABLE
                )
            )
