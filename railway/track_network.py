"""Single-track network: five sections joining six stations."""
from .stations import STATIONS

# Section i joins station i and station i + 1.
SECTIONS = [(i, i + 1) for i in range(len(STATIONS) - 1)]
SECTION_KM = [STATIONS[b].km - STATIONS[a].km for a, b in SECTIONS]
SECTION_NAMES = [f"{STATIONS[a].name}–{STATIONS[b].name}" for a, b in SECTIONS]

# Planned stop at every intermediate station, in minutes.
STOP_MINUTES = {"Superfast": 0, "Express": 1, "Passenger": 2}
MAX_SPEED_KMPH = 100


def route_sections(origin: int, destination: int) -> list[int]:
    """Sections used, in travel order."""
    if origin < destination:
        return list(range(origin, destination))
    return list(range(origin - 1, destination - 1, -1))


def section_run_times(origin: int, destination: int, duration: int, kind: str) -> list[int]:
    """Share the travel time over the sections in proportion to their length.

    Whole minutes are used, and the parts always add up to the exact duration.
    """
    route = route_sections(origin, destination)
    moving = duration - STOP_MINUTES[kind] * (len(route) - 1)
    km = sum(SECTION_KM[s] for s in route)
    exact = [moving * SECTION_KM[s] / km for s in route]
    runs = [int(x) for x in exact]
    # Largest-remainder rounding keeps the total exact.
    order = sorted(range(len(route)), key=lambda i: exact[i] - runs[i], reverse=True)
    for i in order[: moving - sum(runs)]:
        runs[i] += 1
    return runs


def minimum_duration(origin: int, destination: int, kind: str) -> int:
    """Shortest travel time allowed by the 100 km/h model speed limit."""
    route = route_sections(origin, destination)
    km = sum(SECTION_KM[s] for s in route)
    return int(km / MAX_SPEED_KMPH * 60) + 1 + len(route) + STOP_MINUTES[kind] * (len(route) - 1)