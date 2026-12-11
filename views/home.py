"""SMART RAIL CONTROL CENTRE."""
import streamlit as st

from railway.stations import STATIONS
from visualization import theme
from visualization.railway_map import corridor_strip

from . import common


def status() -> str:
    live = st.session_state.live
    if live and live.finished:
        return "Optimization finished"
    if live:
        return "Optimizing" if st.session_state.running else "Paused"
    return "Ready"


def show() -> None:
    config = common.current_config()
    trains = config.problem.trains
    _, initial = common.evaluator().initial()
    st.html(
        '<div class="sr-hero"><h1>🚆 SMART RAIL CONTROL CENTRE</h1>'
        "<p>Comparative Performance Analysis of Genetic Algorithm and Firefly Algorithm "
        "for Railway Train Scheduling Optimization</p>"
        '<div class="sr-chips"><span class="sr-chip">Corridor: Karwar – Goa (Konkan Railway)</span>'
        f'<span class="sr-chip">{len(STATIONS)} stations</span><span class="sr-chip">{len(trains)} trains</span>'
        f'<span class="sr-chip">Scenario: {config.scenario}</span>'
        f'<span class="sr-chip">Status: {status()}</span></div></div>')
    st.html(corridor_strip())
    common.kpi_row([
        ("Total trains", str(len(trains)), "sharing one single track"),
        ("Initial total delay", f"{initial.delay} min", "all trains added together"),
        ("Scheduling conflicts", str(initial.conflicts), "times two trains need the same track"),
        ("Average waiting time", f"{initial.waiting / len(trains):.0f} min", "per train, before optimization"),
    ])
    st.html(
        '<div class="sr-grid">'
        f'<div class="sr-card" style="border-top:4px solid {theme.GA}"><h4>🧬 GENETIC ALGORITHM</h4>'
        "<p>Inspired by natural evolution. Good timetables are combined to create better ones.</p></div>"
        f'<div class="sr-card" style="border-top:4px solid {theme.FA}"><h4>✨ FIREFLY ALGORITHM</h4>'
        "<p>Inspired by the attraction of brighter fireflies. Poor timetables move towards better ones.</p></div></div>")
    if st.button("START RAILWAY SIMULATION", type="primary", icon=":material/play_arrow:", width="stretch"):
        from .live import start
        start("Compare Both Algorithms")
        st.switch_page(st.session_state.pages["live"])
    st.markdown("Our system compares two optimization algorithms to find better train schedules and reduce delays "
                "on a simulated railway corridor.")

    st.subheader("Two-minute guided tour", anchor=False)
    steps = [
        ("corridor", "1. See the corridor", "Real stations, trains moving on one track."),
        ("timetable", "2. Find the problem", "Delays and conflicts in the initial timetable."),
        ("live", "3. Run GA and FA", "Watch both algorithms improve the timetable."),
        ("animate", "4. Watch the trains", "Trains run on the optimized timetable."),
        ("performance", "5. Compare results", "Charts and statistics from 30 runs each."),
        ("verdict", "6. See the verdict", "The winner, decided by the evidence."),
    ]
    for row in (steps[:3], steps[3:]):
        for column, (key, title, text) in zip(st.columns(3), row):
            with column.container(border=True):
                st.page_link(st.session_state.pages[key], label=f"**{title}**")
                st.caption(text)
