"""Turns departure-time changes into a complete, SAFE timetable.

The dispatcher below is shared by the initial timetable, the Genetic Algorithm
and the Firefly Algorithm. Its rules are:

1. Only one train may be inside a single-track section at any time.
2. After a train leaves a section, the section stays clear for `gap` minutes.
3. A train that cannot enter waits at the station (crossing loop).
4. If several trains wait for one section, the higher-priority train goes first;
   equal priorities go in order of arrival.

Because a train only enters a section that is free, every timetable produced
here is safe by construction. `schedule_validator.py` re-checks this separately.
"""
from dataclasses import dataclass
from heapq import heappop, heappush

from .track_network import STOP_MINUTES, route_sections, section_run_times
from .train_data import Train


@dataclass(frozen=True)
class Movement:
    """One train crossing one section."""
    section: int
    from_station: int
    to_station: int
    ready: int  # when the train was ready to leave from_station
    enter: int
    exit: int

    @property
    def wait(self) -> int:
        return self.enter - self.ready


@dataclass(frozen=True)
class Journey:
    train: Train
    departure: int  # timetabled departure (original + adjustment)
    movements: tuple[Movement, ...]

    @property
    def arrival(self) -> int:
        return self.movements[-1].exit

    @property
    def waiting(self) -> int:
        return sum(m.wait for m in self.movements)

    @property
    def delay(self) -> int:
        """Minutes later than the ORIGINAL planned arrival."""
        return max(0, self.arrival - self.train.arrival)


@dataclass(frozen=True)
class Metrics:
    delay: int
    waiting: int
    conflicts: int
    completion: int

    def as_dict(self) -> dict:
        return {"delay": self.delay, "waiting": self.waiting,
                "conflicts": self.conflicts, "completion": self.completion}


@dataclass(frozen=True)
class Timetable:
    journeys: tuple[Journey, ...]
    gap: int
    start: int  # first original departure; completion time is measured from here

    @property
    def delay(self) -> int:
        return sum(j.delay for j in self.journeys)

    @property
    def waiting(self) -> int:
        return sum(j.waiting for j in self.journeys)

    @property
    def completion(self) -> int:
        return max(j.arrival for j in self.journeys) - self.start


class Dispatcher:
    """Pre-computes route data once, then schedules quickly many times."""

    def __init__(self, trains: tuple[Train, ...], gap: int):
        self.trains = tuple(trains)
        self.gap = gap
        self.departures = [t.departure for t in trains]
        self.arrivals = [t.arrival for t in trains]
        self.priorities = [t.priority for t in trains]
        self.routes = [route_sections(t.origin, t.destination) for t in trains]
        self.runs = [section_run_times(t.origin, t.destination, t.duration, t.kind) for t in trains]
        self.stops = [STOP_MINUTES[t.kind] for t in trains]
        self.start = min(self.departures)

    def _dispatch(self, shifts) -> tuple[list, list, int]:
        """Event simulation. Returns (ready times, entry times, total waiting)."""
        routes, runs, stops, priorities, gap = (
            self.routes, self.runs, self.stops, self.priorities, self.gap)
        ready = [[] for _ in routes]
        enter = [[] for _ in routes]
        free = [0] * 5
        queues = [[], [], [], [], []]
        waiting = 0
        # Event = (time, 0, train is ready) or (time, 1, section is clear again)
        events = []
        for i, departure in enumerate(self.departures):
            heappush(events, (departure + int(shifts[i]), 0, i))
        while events:
            now = events[0][0]
            touched = set()
            while events and events[0][0] == now:
                _, kind, item = heappop(events)
                if kind == 0:
                    section = routes[item][len(enter[item])]
                    ready[item].append(now)
                    queues[section].append((priorities[item], now, item))
                    touched.add(section)
                else:
                    touched.add(item)
            for section in touched:
                queue = queues[section]
                if not queue or free[section] > now:
                    continue
                first = min(queue)
                queue.remove(first)
                _, since, i = first
                waiting += now - since
                leg = len(enter[i])
                enter[i].append(now)
                leave = now + runs[i][leg]
                free[section] = leave + gap
                heappush(events, (leave + gap, 1, section))
                if leg + 1 < len(routes[i]):
                    heappush(events, (leave + stops[i], 0, i))
        return ready, enter, waiting

    def quick_metrics(self, shifts) -> tuple[int, int, int]:
        """(delay, waiting, completion) without building objects. Used inside the search."""
        _, enter, waiting = self._dispatch(shifts)
        delay = last = 0
        for i, planned in enumerate(self.arrivals):
            arrival = enter[i][-1] + self.runs[i][-1]
            if arrival > planned:
                delay += arrival - planned
            if arrival > last:
                last = arrival
        return delay, waiting, last - self.start

    def build(self, shifts=None) -> Timetable:
        """Full timetable with every movement of every train."""
        shifts = [0] * len(self.trains) if shifts is None else [int(s) for s in shifts]
        ready, enter, _ = self._dispatch(shifts)
        journeys = []
        for i, train in enumerate(self.trains):
            step = 1 if train.northbound else -1
            moves, station = [], train.origin
            for leg, section in enumerate(self.routes[i]):
                moves.append(Movement(section, station, station + step, ready[i][leg],
                                      enter[i][leg], enter[i][leg] + self.runs[i][leg]))
                station += step
            journeys.append(Journey(train, train.departure + shifts[i], tuple(moves)))
        return Timetable(tuple(journeys), self.gap, self.start)

    def planned(self) -> Timetable:
        """The printed plan if no train ever waited. This one may be UNSAFE."""
        journeys = []
        for i, train in enumerate(self.trains):
            step = 1 if train.northbound else -1
            moves, station, now = [], train.origin, train.departure
            for leg, section in enumerate(self.routes[i]):
                leave = now + self.runs[i][leg]
                moves.append(Movement(section, station, station + step, now, now, leave))
                station, now = station + step, leave + self.stops[i]
            journeys.append(Journey(train, train.departure, tuple(moves)))
        return Timetable(tuple(journeys), self.gap, self.start)