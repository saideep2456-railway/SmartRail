"""Independent safety checks. This file does not trust the dispatcher."""
from dataclasses import dataclass
from itertools import combinations

from .stations import STATIONS
from .timetable import Timetable
from .track_network import SECTION_NAMES, STOP_MINUTES, route_sections, section_run_times
from .train_data import to_clock


@dataclass(frozen=True)
class Conflict:
    section: int
    first: int  # train number that enters first
    second: int
    start: int
    end: int
    opposite: bool

    @property
    def text(self) -> str:
        how = "from opposite directions" if self.opposite else "too close behind each other"
        return (f"Trains {self.first} and {self.second} both need the single track "
                f"{SECTION_NAMES[self.section]} around {to_clock(self.start)}, {how}.")


def find_conflicts(timetable: Timetable) -> list[Conflict]:
    """Every pair of trains that use one section at the same time or without the safety gap."""
    by_section: dict[int, list] = {}
    for journey in timetable.journeys:
        for move in journey.movements:
            by_section.setdefault(move.section, []).append((move.enter, move.exit, journey.train))
    found = []
    for section, uses in sorted(by_section.items()):
        for a, b in combinations(sorted(uses, key=lambda u: (u[0], u[1], u[2].number)), 2):
            if b[0] < a[1] + timetable.gap:
                found.append(Conflict(section, a[2].number, b[2].number, b[0], min(a[1], b[1]),
                                      a[2].northbound != b[2].northbound))
    return found


def validate(timetable: Timetable) -> list[str]:
    """All rule violations in plain English. An empty list means the timetable is safe."""
    problems = [c.text for c in find_conflicts(timetable)]
    for journey in timetable.journeys:
        train, label = journey.train, f"Train {journey.train.number}"
        moves = journey.movements
        if [m.section for m in moves] != route_sections(train.origin, train.destination):
            problems.append(f"{label} does not follow its route.")
            continue
        if moves[0].from_station != train.origin or moves[-1].to_station != train.destination:
            problems.append(f"{label} does not reach {STATIONS[train.destination].name}.")
        runs = section_run_times(train.origin, train.destination, train.duration, train.kind)
        if [m.exit - m.enter for m in moves] != runs:
            problems.append(f"{label} has a wrong running time.")
        if moves[0].enter < journey.departure:
            problems.append(f"{label} leaves before its departure time.")
        for before, after in zip(moves, moves[1:]):
            if after.from_station != before.to_station:
                problems.append(f"{label} jumps between stations.")
            if after.enter < before.exit + STOP_MINUTES[train.kind]:
                problems.append(f"{label} leaves {STATIONS[after.from_station].name} too early.")
    return problems


def is_safe(timetable: Timetable) -> bool:
    return not validate(timetable)


def blocking_train(timetable: Timetable, number: int, move) -> int | None:
    """Which train held the section while `number` waited to enter it."""
    blockers = [(m.exit, j.train.number) for j in timetable.journeys for m in j.movements
                if m.section == move.section and j.train.number != number
                and m.enter < move.enter and m.exit + timetable.gap > move.ready]
    return max(blockers)[1] if blockers else None


def explain_train(timetable: Timetable, conflicts: list[Conflict], number: int) -> list[str]:
    """Simple reasons why a train is delayed or in conflict."""
    journey = next(j for j in timetable.journeys if j.train.number == number)
    lines = []
    for c in conflicts:
        if number in (c.first, c.second):
            other = c.second if number == c.first else c.first
            how = "coming the other way" if c.opposite else "going the same way"
            lines.append(f"Conflict: Train {other}, {how}, needs the same single track "
                         f"{SECTION_NAMES[c.section]} around {to_clock(c.start)}.")
    for move in journey.movements:
        if move.wait:
            blocker = blocking_train(timetable, number, move)
            lines.append(f"Waits {move.wait} min at {STATIONS[move.from_station].name} "
                         f"until Train {blocker} has cleared the track.")
    if journey.delay:
        lines.append(f"Result: it arrives at {to_clock(journey.arrival)} instead of "
                     f"{to_clock(journey.train.arrival)}, {journey.delay} min late.")
    elif lines:
        lines.append("Result: it goes first, so it still arrives on time.")
    else:
        lines.append("No other train is in its way. It runs on time.")
    return lines