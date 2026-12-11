"""Stations of the Karwar-Madgaon section of the Konkan Railway.

The stations are real and listed in their real south-to-north order.
Coordinates are those published on each station's Wikipedia page; the chainage
(distance along the line) is approximate and rebased so that Karwar is km 0.
Loliem is SOUTH of Canacona, so it comes first when travelling from Karwar.
"""
from dataclasses import dataclass


@dataclass(frozen=True)
class Station:
    name: str
    code: str
    state: str
    lat: float
    lon: float
    km: float


STATIONS: tuple[Station, ...] = (
    Station("Karwar", "KAWR", "Karnataka", 14.8201, 74.1826, 0.0),
    Station("Asnoti", "AT", "Karnataka", 14.8763, 74.1476, 7.8),
    Station("Loliem", "LOL", "Goa", 14.9393, 74.0883, 15.9),
    Station("Canacona", "CNO", "Goa", 15.0069, 74.0394, 25.8),
    Station("Balli", "BLLI", "Goa", 15.1517, 74.0212, 42.4),
    Station("Madgaon", "MAO", "Goa", 15.2677, 73.9711, 58.6),
)

STATION_NAMES = [s.name for s in STATIONS]
STATION_INDEX = {s.name: i for i, s in enumerate(STATIONS)}
TOTAL_KM = STATIONS[-1].km