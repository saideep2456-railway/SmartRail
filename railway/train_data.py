"""FICTIONAL experimental trains and the three test scenarios.

Nothing in this file is real Indian Railways operating information.
"""
from dataclasses import dataclass, replace

from .stations import STATION_INDEX, STATIONS
from .track_network import minimum_duration

TRAIN_TYPES = ["Superfast", "Express", "Passenger"]
DEFAULT_PRIORITY = {"Superfast": 1, "Express": 2, "Passenger": 3}


@dataclass(frozen=True)
class Train:
    number: int
    name: str
    kind: str
    origin: int
    destination: int
    departure: int  # minutes after midnight
    duration: int  # planned travel time in minutes
    priority: int  # 1 = goes first, 3 = goes last

    @property
    def arrival(self) -> int:
        return self.departure + self.duration

    @property
    def northbound(self) -> bool:
        return self.destination > self.origin

    @property
    def direction(self) -> str:
        return "Northbound" if self.northbound else "Southbound"

    @property
    def route(self) -> str:
        return f"{STATIONS[self.origin].name} → {STATIONS[self.destination].name}"

    def reversed(self) -> "Train":
        return replace(self, origin=self.destination, destination=self.origin)


@dataclass(frozen=True)
class Scenario:
    key: str
    title: str
    summary: str
    trains: tuple[Train, ...]
    gap: int  # minutes a section must stay clear between two trains


def to_minutes(text: str) -> int:
    hours, minutes = str(text).strip().split(":")
    value = int(hours) * 60 + int(minutes)
    if not (0 <= int(minutes) < 60 and 0 <= value < 24 * 60):
        raise ValueError(f"'{text}' is not a valid time")
    return value


def to_clock(minutes: float) -> str:
    minutes = int(round(minutes))
    return f"{minutes // 60 % 24:02d}:{minutes % 60:02d}"


def validate_train(train: Train) -> list[str]:
    """Return plain-English problems with one train (empty list = valid)."""
    problems = []
    label = f"Train {train.number}"
    if train.origin == train.destination:
        return [f"{label}: the start and destination must be different."]
    shortest = minimum_duration(train.origin, train.destination, train.kind)
    if train.duration < shortest:
        problems.append(f"{label}: {train.duration} min is too fast. Use at least {shortest} min.")
    if train.duration > 300:
        problems.append(f"{label}: use a travel time of 300 min or less.")
    if train.priority not in (1, 2, 3):
        problems.append(f"{label}: priority must be 1, 2 or 3.")
    return problems


def _t(number, name, kind, origin, destination, departure, duration, priority=None) -> Train:
    return Train(number, name, kind, STATION_INDEX[origin], STATION_INDEX[destination],
                 to_minutes(departure), duration, priority or DEFAULT_PRIORITY[kind])


_K, _A, _L, _C, _B, _M = "Karwar", "Asnoti", "Loliem", "Canacona", "Balli", "Madgaon"

NORMAL = Scenario(
    "normal", "Normal Operations", "6 trains with normal gaps between departures.",
    (
        _t(101, "Sagar Express", "Express", _K, _M, "08:00", 64),
        _t(102, "Goa Passenger", "Passenger", _M, _K, "08:10", 82),
        _t(103, "Konkan Superfast", "Superfast", _K, _B, "08:30", 38),
        _t(104, "Balli Passenger", "Passenger", _B, _K, "08:45", 60),
        _t(105, "Coastal Express", "Express", _M, _K, "09:20", 64),
        _t(106, "Karwar Passenger", "Passenger", _K, _M, "09:35", 82),
    ), 2)

DENSE = Scenario(
    "dense", "High Train Density", "10 trains leave close together, so conflicts increase.",
    (
        _t(101, "Sagar Express", "Express", _K, _M, "08:00", 64),
        _t(102, "Goa Passenger", "Passenger", _M, _K, "08:10", 82),
        _t(103, "Konkan Superfast", "Superfast", _K, _B, "08:30", 38),
        _t(104, "Balli Passenger", "Passenger", _B, _K, "08:40", 60),
        _t(105, "Coastal Express", "Express", _M, _K, "09:05", 64),
        _t(106, "Karwar Passenger", "Passenger", _K, _M, "09:15", 82),
        _t(107, "Zuari Superfast", "Superfast", _M, _K, "09:45", 52),
        _t(108, "Canacona Passenger", "Passenger", _K, _C, "10:00", 38),
        _t(109, "Kali Express", "Express", _K, _M, "10:20", 64),
        _t(110, "Loliem Passenger", "Passenger", _M, _L, "10:30", 60),
    ), 2)

HEAVY = Scenario(
    "heavy", "Heavy Congestion", "15 trains, a larger safety gap and mixed priorities.",
    (
        _t(101, "Sagar Express", "Express", _K, _M, "08:00", 64),
        _t(102, "Goa Passenger", "Passenger", _M, _K, "08:10", 82),
        _t(103, "Konkan Superfast", "Superfast", _K, _B, "08:25", 38),
        _t(104, "Balli Passenger", "Passenger", _B, _K, "08:35", 60),
        _t(105, "Coastal Express", "Express", _M, _K, "09:00", 64),
        _t(106, "Karwar Passenger", "Passenger", _K, _M, "09:10", 82),
        _t(107, "Zuari Superfast", "Superfast", _M, _K, "09:40", 52),
        _t(108, "Canacona Passenger", "Passenger", _K, _C, "09:50", 38),
        _t(109, "Kali Express", "Express", _K, _M, "10:10", 64),
        _t(110, "Loliem Passenger", "Passenger", _M, _L, "10:20", 60),
        _t(111, "Mandovi Superfast", "Superfast", _K, _M, "10:45", 52),
        _t(112, "Asnoti Passenger", "Passenger", _M, _A, "11:00", 72),
        _t(113, "Talpona Express", "Express", _C, _M, "11:15", 38),
        _t(114, "Galgibaga Express", "Express", _M, _K, "11:35", 64),
        _t(115, "Dudhsagar Superfast", "Superfast", _K, _M, "11:45", 52),
    ), 3)
SCENARIOS = {s.key: s for s in (NORMAL, DENSE, HEAVY)}


def trains_for(scenario: Scenario, count: int) -> tuple[Train, ...]:
    """First `count` trains of a scenario, topped up from the 15-train list."""
    trains = list(scenario.trains[:count])
    trains += [t for t in HEAVY.trains if t.number not in {x.number for x in trains}]
    return tuple(trains[:count])