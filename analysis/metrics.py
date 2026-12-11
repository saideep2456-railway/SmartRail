"""Before-and-after tables and percentage improvements."""
import pandas as pd

from railway.stations import STATIONS
from railway.timetable import Timetable
from railway.train_data import to_clock

METRIC_LABELS = {
    "delay": "Total delay (min)",
    "waiting": "Waiting time (min)",
    "conflicts": "Scheduling conflicts",
    "completion": "Completion time (min)",
    "cost": "Scheduling cost",
}


def improvement(initial: float, optimized: float) -> float | None:
    """((initial - optimized) / initial) x 100. None when only the initial value is zero."""
    if initial == 0:
        return 0.0 if optimized == 0 else None
    return (initial - optimized) / initial * 100


def improvement_text(initial: float, optimized: float) -> str:
    value = improvement(initial, optimized)
    if value is None:
        return "n/a (started at 0)"
    if abs(value) < 0.05:
        return "no change"
    return f"{abs(value):.1f}% {'lower' if value > 0 else 'higher'}"


def train_status(delay: int) -> str:
    return "On time" if delay == 0 else f"{delay} min late"


def timetable_frame(timetable: Timetable, baseline: Timetable) -> pd.DataFrame:
    """Original and new times side by side. `baseline` supplies each train's initial delay."""
    before = {j.train.number: j for j in baseline.journeys}
    return pd.DataFrame([{
        "Train": j.train.number, "Name": j.train.name,
        "From": STATIONS[j.train.origin].name, "To": STATIONS[j.train.destination].name,
        "Original departure": to_clock(j.train.departure), "Optimized departure": to_clock(j.departure),
        "Departure change (min)": j.departure - j.train.departure,
        "Original arrival": to_clock(j.train.arrival), "Optimized arrival": to_clock(j.arrival),
        "Initial delay (min)": before[j.train.number].delay, "Delay (min)": j.delay,
        "Waiting (min)": j.waiting, "Status": train_status(j.delay),
    } for j in timetable.journeys])
