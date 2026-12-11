"""Where every train is at any moment. The animation draws exactly this data."""
from railway.schedule_validator import blocking_train
from railway.stations import STATIONS
from railway.timetable import Dispatcher, Timetable
from railway.train_data import to_clock


def build_tracks(timetable: Timetable) -> list[dict]:
    """Split each journey into segments: moving, waiting, or stopped at a station.

    `late` is the delay (against the original plan) at the start of the segment.
    """
    trains = tuple(j.train for j in timetable.journeys)
    plan = Dispatcher(trains, timetable.gap).planned()
    tracks = []
    for journey, original in zip(timetable.journeys, plan.journeys):
        train, segments = journey.train, []
        previous = None
        for move, planned in zip(journey.movements, original.movements):
            if previous is not None and move.ready > previous[0].exit:
                segments.append({"state": "stopped", "t0": previous[0].exit, "t1": move.ready,
                                 "a": move.from_station, "b": move.from_station,
                                 "late": previous[0].exit - previous[1].exit})
            if move.wait:
                segments.append({"state": "waiting", "t0": move.ready, "t1": move.enter,
                                 "a": move.from_station, "b": move.from_station,
                                 "late": move.ready - planned.enter,
                                 "by": blocking_train(timetable, train.number, move)})
            segments.append({"state": "moving", "t0": move.enter, "t1": move.exit,
                             "a": move.from_station, "b": move.to_station,
                             "late": move.enter - planned.enter})
            previous = (move, planned)
        tracks.append({"number": train.number, "name": train.name, "kind": train.kind,
                       "from": train.origin, "to": train.destination,
                       "departure": journey.departure, "arrival": journey.arrival,
                       "planned": train.arrival, "delay": journey.delay, "segments": segments})
    return tracks


def state_at(track: dict, time: float) -> dict:
    """State of one train at a given minute (same rules as the animation)."""
    segments = track["segments"]
    if time < segments[0]["t0"]:
        return {"state": "scheduled", "km": STATIONS[track["from"]].km, "section": None}
    if time >= track["arrival"]:
        return {"state": "completed", "km": STATIONS[track["to"]].km, "section": None}
    for s in segments:
        if s["t0"] <= time < s["t1"]:
            a, b = STATIONS[s["a"]].km, STATIONS[s["b"]].km
            share = (time - s["t0"]) / (s["t1"] - s["t0"])
            section = min(s["a"], s["b"]) if s["state"] == "moving" else None
            return {"state": s["state"], "km": a + (b - a) * share, "section": section}
    raise ValueError("Gap in journey")


def event_log(tracks: list[dict]) -> list[dict]:
    """Every start, arrival, wait, restart and finish, in time order."""
    events = []
    for track in tracks:
        number, first = track["number"], True
        for s in track["segments"]:
            here, there = STATIONS[s["a"]].name, STATIONS[s["b"]].name
            if s["state"] == "waiting":
                events.append((s["t0"], number, "wait", f"waits at {here} for Train {s['by']}"))
            elif s["state"] == "moving":
                text = f"starts its journey from {here}" if first else f"leaves {here}"
                events.append((s["t0"], number, "start" if first else "go", text))
                first = False
                if s["b"] == track["to"]:
                    late = f"{track['delay']} min late" if track["delay"] else "on time"
                    events.append((s["t1"], number, "done", f"completes its journey at {there}, {late}"))
                else:
                    events.append((s["t1"], number, "arrive", f"reaches {there}"))
    order = {"arrive": 0, "done": 1, "wait": 2, "go": 3, "start": 4}
    events.sort(key=lambda e: (e[0], order[e[2]], e[1]))
    return [{"t": t, "clock": to_clock(t), "train": n, "type": k, "text": text}
            for t, n, k, text in events]
