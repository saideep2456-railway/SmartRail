"""Step 2: the initial timetable and its problems."""
from html import escape

import pandas as pd
import streamlit as st

from railway.schedule_validator import explain_train, find_conflicts
from railway.train_data import to_clock
from visualization import theme
from visualization.railway_map import time_distance

from . import common


def train_states(operated, conflicts) -> dict[int, str]:
    """Delayed = has to wait. Conflict = clashes with a train but gets to go first."""
    clashing = {n for c in conflicts for n in (c.first, c.second)}
    return {j.train.number: "Delayed" if j.delay else "Conflict" if j.train.number in clashing else "On time"
            for j in operated.journeys}


def show() -> None:
    common.header("Initial Timetable", "The plan before optimization. Click a train to see what goes wrong.")
    evaluator = common.evaluator()
    operated, metrics = evaluator.initial()
    plan = evaluator.dispatcher.planned()
    conflicts = find_conflicts(plan)
    states = train_states(operated, conflicts)
    common.kpi_row([
        ("Scheduling conflicts", str(metrics.conflicts), "in the printed plan"),
        ("Total delay", f"{metrics.delay} min", "when the plan is operated safely"),
        ("Waiting time", f"{metrics.waiting} min", "trains standing at stations"),
        ("Completion time", f"{metrics.completion} min", "first departure to last arrival"),
    ])

    frame = pd.DataFrame([{
        "Train": j.train.number, "Name": j.train.name, "Type": j.train.kind, "Route": j.train.route,
        "Departure": to_clock(j.train.departure), "Planned arrival": to_clock(j.train.arrival),
        "Expected arrival": to_clock(j.arrival), "Delay (min)": j.delay, "Status": states[j.train.number],
    } for j in operated.journeys])
    colours = {"On time": theme.GOOD, "Delayed": theme.BAD, "Conflict": theme.WARN}
    styled = frame.style.map(
        lambda s: f"background-color: {theme.rgba(colours[s], .32)}; color: {theme.TEXT}; font-weight: 600",
        subset=["Status"])
    chosen = st.dataframe(styled, hide_index=True, on_select="rerun", selection_mode="single-row",
                          height=38 + 35 * len(frame), key="initial_table")
    st.caption("Green: on time. Orange: in conflict, but allowed to go first. Red: must wait, so it arrives late. "
               "Trains and times are fictional.")

    rows = chosen.selection.rows
    worst = max(range(len(frame)), key=lambda i: operated.journeys[i].delay)
    journey = operated.journeys[rows[0] if rows and rows[0] < len(frame) else worst]
    train, state = journey.train, states[journey.train.number]
    left, right = st.columns([1, 2])
    with left:
        st.html(f'<div class="sr-card" style="border-left:6px solid {colours[state]}">'
                f"<h4>Train {train.number} – {escape(train.name)}</h4><p>Type: {train.kind}<br>Route: {train.route}"
                f"<br>Departure: {to_clock(train.departure)}<br>Planned arrival: {to_clock(train.arrival)}"
                f'<br>Expected arrival: {to_clock(journey.arrival)}</p><b style="color:{colours[state]}">'
                f"Status: {state}</b></div>")
    with right:
        st.markdown(f"**Why is Train {train.number} {state.lower()}?**")
        for line in explain_train(operated, conflicts, train.number):
            st.markdown(f"- {line}")
        if not rows:
            st.caption("This is the most delayed train. Click another row in the table to see its story.")

    common.chart(time_distance(plan, "Initial plan: where trains clash", conflicts=True), "plan_diagram",
                 "Each line is one train moving along the corridor. An orange cross marks two trains that need the "
                 "same single track at the same time.")
    common.next_page("live", "Next: let the algorithms improve it")
