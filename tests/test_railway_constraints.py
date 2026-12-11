"""Railway model: geography, movement, safety."""
from dataclasses import replace

import numpy as np
import pytest

from railway.schedule_validator import explain_train, find_conflicts, is_safe, validate
from railway.stations import STATION_NAMES, STATIONS
from railway.timetable import Dispatcher
from railway.track_network import MAX_SPEED_KMPH, SECTION_KM, route_sections, section_run_times
from railway.train_data import SCENARIOS, Train, to_clock, to_minutes, trains_for, validate_train
from simulation.train_movement import build_tracks, event_log, state_at

SCENARIO_LIST = list(SCENARIOS.values())


def random_shifts(scenario, seed):
    return np.random.default_rng(seed).integers(-10, 41, len(scenario.trains))


def test_station_order_is_geographical():
    assert STATION_NAMES == ["Karwar", "Asnoti", "Loliem", "Canacona", "Balli", "Madgaon"]
    assert all(a.lat < b.lat and a.lon > b.lon and a.km < b.km for a, b in zip(STATIONS, STATIONS[1:]))
    assert [s.state for s in STATIONS] == ["Karnataka"] * 2 + ["Goa"] * 4


def test_scenarios_match_the_brief():
    assert [len(s.trains) for s in SCENARIO_LIST] == [6, 10, 15]
    assert SCENARIOS["heavy"].gap > SCENARIOS["normal"].gap
    for scenario in SCENARIO_LIST:
        assert {t.northbound for t in scenario.trains} == {True, False}
        assert not [p for t in scenario.trains for p in validate_train(t)]
        assert len({t.number for t in scenario.trains}) == len(scenario.trains)


def test_routes_and_run_times():
    assert route_sections(0, 5) == [0, 1, 2, 3, 4]
    assert route_sections(4, 1) == [3, 2, 1]
    for t in SCENARIOS["heavy"].trains:
        runs = section_run_times(t.origin, t.destination, t.duration, t.kind)
        assert all(r >= 1 for r in runs)
        for section, minutes in zip(route_sections(t.origin, t.destination), runs):
            assert SECTION_KM[section] / minutes * 60 <= MAX_SPEED_KMPH


def test_initial_plans_contain_designed_conflicts():
    counts = [len(find_conflicts(Dispatcher(s.trains, s.gap).planned())) for s in SCENARIO_LIST]
    assert 0 < counts[0] < counts[1] < counts[2]


@pytest.mark.parametrize("scenario", SCENARIO_LIST, ids=lambda s: s.key)
def test_every_decoded_timetable_is_safe_and_complete(scenario):
    dispatcher = Dispatcher(scenario.trains, scenario.gap)
    for seed in range(150):
        shifts = random_shifts(scenario, seed)
        timetable = dispatcher.build(shifts)
        assert validate(timetable) == []
        assert dispatcher.quick_metrics(shifts) == (timetable.delay, timetable.waiting, timetable.completion)
        for j in timetable.journeys:
            assert j.movements[-1].to_station == j.train.destination
            # Arrival = departure + planned travel time + waiting
            assert j.arrival == j.departure + j.train.duration + j.waiting


def test_minute_by_minute_section_occupancy():
    """Brute-force check that does not use the validator."""
    scenario = SCENARIOS["heavy"]
    tracks = build_tracks(Dispatcher(scenario.trains, scenario.gap).build(random_shifts(scenario, 7)))
    for minute in range(7 * 60, 18 * 60):
        for time in (minute, minute + 0.5):
            busy = [s["section"] for s in (state_at(t, time) for t in tracks) if s["section"] is not None]
            assert len(busy) == len(set(busy))


def test_validator_detects_unsafe_and_broken_timetables():
    s = SCENARIOS["normal"]
    dispatcher = Dispatcher(s.trains, s.gap)
    assert not is_safe(dispatcher.planned())
    safe = dispatcher.build()
    journey = safe.journeys[0]
    too_fast = replace(journey.movements[1], exit=journey.movements[1].exit - 3)
    broken = replace(journey, movements=(journey.movements[0], too_fast, *journey.movements[2:]))
    assert validate(replace(safe, journeys=(broken, *safe.journeys[1:])))


def test_two_opposite_trains_by_hand():
    """Both want Balli-Madgaon. The second must wait for the first plus the gap."""
    trains = (Train(1, "A", "Express", 4, 5, 480, 20, 2), Train(2, "B", "Express", 5, 4, 485, 20, 2))
    timetable = Dispatcher(trains, 2).build()
    assert timetable.journeys[0].arrival == 500
    assert timetable.journeys[1].movements[0].enter == 502
    assert (timetable.delay, timetable.waiting, timetable.completion) == (17, 17, 42)


def test_priority_decides_who_goes_first():
    blocker = Train(1, "A", "Express", 4, 5, 480, 20, 2)
    low, high = Train(2, "B", "Passenger", 5, 4, 485, 20, 3), Train(3, "C", "Superfast", 5, 4, 490, 20, 1)
    low_journey, high_journey = Dispatcher((blocker, low, high), 2).build().journeys[1:]
    assert high_journey.movements[0].enter < low_journey.movements[0].enter


def test_movement_is_continuous_and_stays_on_the_line():
    scenario = SCENARIOS["dense"]
    for track in build_tracks(Dispatcher(scenario.trains, scenario.gap).build()):
        assert all(a["t1"] == b["t0"] for a, b in zip(track["segments"], track["segments"][1:]))
        previous = None
        for step in range((track["arrival"] - track["departure"]) * 4 + 1):
            km = state_at(track, track["departure"] + step / 4)["km"]
            assert 0 <= km <= STATIONS[-1].km
            assert previous is None or abs(km - previous) < 1.0
            previous = km
        assert state_at(track, track["arrival"])["state"] == "completed"


def test_event_log_tells_the_whole_story():
    scenario = SCENARIOS["normal"]
    events = event_log(build_tracks(Dispatcher(scenario.trains, scenario.gap).build()))
    assert [e["t"] for e in events] == sorted(e["t"] for e in events)
    assert {e["type"] for e in events} == {"start", "arrive", "wait", "go", "done"}
    assert sum(e["type"] == "done" for e in events) == len(scenario.trains)
    assert not any("None" in e["text"] for e in events)


def test_explanations_cover_every_train():
    for s in SCENARIO_LIST:
        dispatcher = Dispatcher(s.trains, s.gap)
        conflicts = find_conflicts(dispatcher.planned())
        for t in s.trains:
            lines = explain_train(dispatcher.build(), conflicts, t.number)
            assert lines and "None" not in " ".join(lines)


def test_time_parsing_and_train_count():
    assert to_minutes("08:30") == 510 and to_clock(510) == "08:30"
    for bad in ("24:00", "08:75", "abc", ""):
        with pytest.raises(ValueError):
            to_minutes(bad)
    assert [len(trains_for(SCENARIOS["normal"], n)) for n in (2, 6, 12, 15)] == [2, 6, 12, 15]
