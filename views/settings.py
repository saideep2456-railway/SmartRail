"""Beginner-friendly settings."""
from dataclasses import replace

import pandas as pd
import streamlit as st

from algorithms.firefly_algorithm import FASettings
from algorithms.genetic_algorithm import GASettings
from railway.stations import STATION_INDEX, STATION_NAMES, STATIONS
from railway.train_data import TRAIN_TYPES, Train, to_clock, to_minutes, validate_train

from . import common

MAX_TRAINS = 15


def _to_frame(trains) -> pd.DataFrame:
    return pd.DataFrame([{
        "Number": t.number, "Name": t.name, "Type": t.kind, "From": STATIONS[t.origin].name,
        "To": STATIONS[t.destination].name, "Departure": to_clock(t.departure), "Travel time (min)": t.duration,
        "Priority": t.priority, "Direction": t.direction} for t in trains])


def parse_trains(frame: pd.DataFrame) -> tuple[tuple[Train, ...], list[str]]:
    """Read the edited table. Returns (trains, problems)."""
    trains, problems = [], []
    frame = frame.drop(columns="Direction", errors="ignore").dropna(how="all")
    for position, row in enumerate(frame.to_dict("records"), start=1):
        if any(pd.isna(v) for v in row.values()):
            problems.append(f"Row {position}: fill in every column.")
            continue
        try:
            departure = to_minutes(row["Departure"])
        except ValueError:
            problems.append(f"Row {position}: write the departure as HH:MM, for example 08:30.")
            continue
        train = Train(int(row["Number"]), str(row["Name"]).strip()[:40], row["Type"], STATION_INDEX[row["From"]],
                      STATION_INDEX[row["To"]], departure, int(row["Travel time (min)"]), int(row["Priority"]))
        problems += validate_train(train)
        trains.append(train)
    numbers = [t.number for t in trains]
    if len(set(numbers)) < len(numbers):
        problems.append("Every train needs a different number.")
    if not problems and not 2 <= len(trains) <= MAX_TRAINS:
        problems.append(f"Use between 2 and {MAX_TRAINS} trains.")
    if not problems and min(t.departure for t in trains) < 15:
        problems.append("The first departure must be 00:15 or later.")
    return tuple(trains), problems


def _store(name: str, widget: str) -> None:
    st.session_state[name] = st.session_state[widget]
    common.reset_live()


def _store_setting(algorithm: str, field: str, widget: str) -> None:
    st.session_state[algorithm] = replace(st.session_state[algorithm], **{field: st.session_state[widget]})
    common.reset_live()


def _slider(name, label, low, high, step, text):
    st.slider(label, low, high, st.session_state[name], step, key=f"w_{name}", help=text,
              on_change=_store, args=(name, f"w_{name}"))
    st.caption(text)


def _algorithm_slider(algorithm, field, label, low, high, step, text):
    key = f"w_{algorithm}_{field}"
    st.slider(label, low, high, getattr(st.session_state[algorithm], field), step, key=key,
              on_change=_store_setting, args=(algorithm, field, key))
    st.caption(text)


def _restore() -> None:
    for name in ("population", "iterations", "runs", "ga", "fa", "window", "speed"):
        st.session_state[name] = common.DEFAULTS[name]
    st.session_state.trains = None
    for key in [k for k in st.session_state if str(k).startswith("w_")]:
        del st.session_state[key]
    common.reset_live()


def show() -> None:
    common.header("Settings", "The default values work well. Change them only if you want to experiment.")
    s = st.session_state
    st.button("Restore default settings", icon=":material/restart_alt:", on_click=_restore)

    st.subheader("Common settings", anchor=False)
    left, right = st.columns(2)
    with left:
        count = len(common.current_trains())
        st.slider("Number of trains", 2, MAX_TRAINS, count, key=f"w_count_{s.scenario}_{count}",
                  on_change=lambda: common.set_train_count(s[f"w_count_{s.scenario}_{count}"]))
        st.caption("More trains make the corridor busier.")
        _slider("iterations", "Number of iterations", 20, 200, 10, "How many times each algorithm improves its timetables.")
    with right:
        _slider("population", "Population size", 10, 60, 5, "How many timetables each algorithm works on at once.")
        speeds = ["Slow", "Normal", "Fast"]
        st.select_slider("Simulation speed", speeds, s.speed, key="w_speed", on_change=lambda: s.update(speed=s.w_speed))
        st.caption("How fast the Live Optimization screen moves. It does not change the result.")

    with st.expander("Advanced settings"):
        left, right = st.columns(2)
        with left:
            st.markdown("**Genetic Algorithm**")
            _algorithm_slider("ga", "crossover", "Crossover probability", 0.0, 1.0, 0.05,
                              "How often two timetables are combined.")
            _algorithm_slider("ga", "mutation", "Mutation probability", 0.0, 0.5, 0.01,
                              "How often a departure is changed at random.")
            _algorithm_slider("ga", "elitism", "Elitism", 0, 5, 1,
                              "How many of the best timetables are kept unchanged.")
        with right:
            st.markdown("**Firefly Algorithm**")
            _algorithm_slider("fa", "alpha", "Alpha (randomness)", 0.0, 0.5, 0.01, "Size of the random changes.")
            _algorithm_slider("fa", "beta", "Beta (attraction)", 0.1, 1.0, 0.05,
                              "How strongly a brighter firefly attracts others.")
            _algorithm_slider("fa", "gamma", "Gamma (fading)", 0.0, 10.0, 0.5,
                              "How quickly attraction fades with distance.")
        st.markdown("**Rules for both algorithms**")
        _slider("window", "Allowed departure change (minutes)", -20, 60, 5,
                "How much earlier or later a train may leave. With no earlier departures, waiting still falls but "
                "total delay improves much less.")
        _slider("runs", "Independent runs per algorithm", 5, 30, 5, "30 runs are recommended for the statistical test.")
        if not s.window[0] <= 0 <= s.window[1] or s.window[0] == s.window[1]:
            s.window = common.DEFAULTS["window"]
            st.warning("The range must include 0, so the original timetable stays possible. It was set back to default.")

    st.subheader("Trains", anchor=False)
    st.caption("Edit any cell, add or delete rows, then apply. Priority 1 goes first. All trains are fictional.")
    trains = common.current_trains()
    version = hash(trains)
    edited = st.data_editor(
        _to_frame(trains), num_rows="dynamic", hide_index=True, key=f"trains_{version}", column_config={
            "Number": st.column_config.NumberColumn(min_value=1, max_value=999, step=1),
            "Type": st.column_config.SelectboxColumn(options=TRAIN_TYPES),
            "From": st.column_config.SelectboxColumn(options=STATION_NAMES),
            "To": st.column_config.SelectboxColumn(options=STATION_NAMES),
            "Departure": st.column_config.TextColumn(help="24-hour time, HH:MM", validate=r"^([01]?\d|2[0-3]):[0-5]\d$"),
            "Travel time (min)": st.column_config.NumberColumn(min_value=5, max_value=300, step=1),
            "Priority": st.column_config.SelectboxColumn(options=[1, 2, 3]),
            "Direction": st.column_config.TextColumn(disabled=True, help="Follows from the two stations")})
    left, middle, right = st.columns([1.2, 2, 1.2], vertical_alignment="bottom")
    if left.button("Apply train changes", type="primary", width="stretch"):
        parsed, problems = parse_trains(edited)
        if problems:
            for problem in problems:
                st.error(problem)
        else:
            s.trains = parsed
            common.reset_live()
            st.rerun()
    number = middle.selectbox("Reverse the direction of", [t.number for t in trains],
                              format_func=lambda n: next(f"Train {t.number}: {t.route}" for t in trains if t.number == n))
    if right.button("Reverse direction", width="stretch"):
        s.trains = tuple(t.reversed() if t.number == number else t for t in trains)
        common.reset_live()
        st.rerun()
