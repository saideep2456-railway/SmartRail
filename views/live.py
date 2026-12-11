"""Step 3: watch the algorithms improve the timetable."""
from html import escape

import streamlit as st

from analysis.metrics import improvement_text
from railway.train_data import to_clock
from simulation.simulation_engine import LiveSimulation
from visualization import theme
from visualization.comparison_charts import convergence

from . import common

MODES = {"Run Genetic Algorithm": ("GA",), "Run Firefly Algorithm": ("FA",),
         "Compare Both Algorithms": ("GA", "FA")}
# Seconds between screen updates, and iterations calculated per update.
SPEEDS = {"Slow": (0.8, 1), "Normal": (0.6, 3), "Fast": (0.5, 10)}
STAGES = {
    "GA": ["Selection: choosing the better timetables", "Crossover: combining parts of two timetables",
           "Mutation: making small departure changes", "Elitism: keeping the best timetables safe"],
    "FA": ["Brightness: better timetables shine brighter", "Attraction: poorer timetables look for brighter ones",
           "Movement: departures shift towards better timetables", "Exploration: small random changes are tried"],
}


def start(mode: str) -> None:
    st.session_state.mode = mode
    st.session_state.live = LiveSimulation(common.current_config(), MODES[mode], st.session_state.seed)
    st.session_state.running = True


def _run_again() -> None:
    st.session_state.seed += 1
    start(st.session_state.mode)


def _set_running(value: bool) -> None:
    st.session_state.running = value


def _pick_mode() -> None:
    st.session_state.mode = st.session_state.mode_widget
    common.reset_live()


def _pick_speed() -> None:
    st.session_state.speed = st.session_state.speed_widget


def _timetable_rows(journeys, before) -> list[list[str]]:
    rows = []
    for j in journeys:
        shift = j.departure - j.train.departure
        delay = (f'<span class="sr-bad">{j.delay} min</span>' if j.delay
                 else '<span class="sr-good">On time</span>')
        rows.append([f"<b>{j.train.number}</b>", escape(j.train.route), to_clock(j.train.departure),
                     f"{to_clock(j.departure)}" + (f' <span class="sr-note">({shift:+d})</span>' if shift else ""),
                     f"{before[j.train.number]} min", delay])
    return rows


def _panel() -> None:
    """Redrawn on a timer while running, without freezing the page."""
    live: LiveSimulation = st.session_state.live
    if st.session_state.running:
        live.advance(SPEEDS[st.session_state.speed][1])
    config = live.config
    st.progress(live.progress, text=f"Iteration {live.iteration} of {config.iterations}")
    first = next(iter(live.optimizers.values()))
    initial_timetable, initial = first.evaluator.initial()
    before = {j.train.number: j.delay for j in initial_timetable.journeys}

    columns = st.columns(len(live.optimizers))
    for column, (key, optimizer) in zip(columns, live.optimizers.items()):
        timetable = live.best_timetable(key)
        metrics = optimizer.evaluator.metrics(timetable)
        stage = ("Finished: the best timetable found is shown below" if live.finished
                 else STAGES[key][live.iteration // SPEEDS[st.session_state.speed][1] % 4])
        with column:
            st.html(
                f'<div class="sr-card" style="border-top:4px solid {theme.SERIES[key]}">'
                f"<h4>{optimizer.name}</h4><p>{stage}</p>"
                '<div class="sr-grid" style="grid-template-columns:repeat(auto-fit,minmax(88px,1fr))">'
                f'<div><div class="sr-label">Best cost</div><div class="sr-value">{optimizer.best_cost:.1f}</div></div>'
                f'<div><div class="sr-label">Delay (min)</div><div class="sr-value">{metrics.delay}</div></div>'
                f'<div><div class="sr-label">Waiting (min)</div><div class="sr-value">{metrics.waiting}</div></div>'
                f'<div><div class="sr-label">Conflicts</div><div class="sr-value">{metrics.conflicts}</div></div></div>'
                f'<p>Delay: <span class="sr-good">{improvement_text(initial.delay, metrics.delay)}</span> than the '
                f'initial {initial.delay} min. Waiting: <span class="sr-good">'
                f"{improvement_text(initial.waiting, metrics.waiting)}</span> than {initial.waiting} min. "
                f"Timetables tested: {optimizer.evaluations:,}.</p></div>")
    common.chart(convergence({k: o.history for k, o in live.optimizers.items()},
                             "Live progress: best scheduling cost found so far", config.iterations), "live_convergence",
                 "The line can only go down, because the best timetable is always kept. When it goes flat, "
                 "the algorithm has converged. The line starts at the best of the first random timetables.")
    for column, (key, optimizer) in zip(st.columns(len(live.optimizers)), live.optimizers.items()):
        with column:
            st.markdown(f"**Best timetable so far: {optimizer.name}**")
            common.table(["Train", "Route", "Old time", "New time", "Old delay", "New delay"],
                         _timetable_rows(live.best_timetable(key).journeys, before))
    if live.finished and st.session_state.running:
        st.session_state.running = False
        st.rerun()


def show() -> None:
    common.header("Live Optimization", "Both algorithms start from the same timetables and try to improve them.")
    s = st.session_state
    s.setdefault("mode", "Compare Both Algorithms")
    left, right = st.columns([3, 1.4])
    left.segmented_control("What do you want to run?", list(MODES), default=s.mode, required=True,
                           key="mode_widget", on_change=_pick_mode)
    right.segmented_control("Simulation speed", list(SPEEDS), default=s.speed, required=True,
                            key="speed_widget", on_change=_pick_speed)
    live, running = s.live, s.running
    done = bool(live and live.finished)
    buttons = st.columns(5)
    buttons[0].button("Start", icon=":material/play_arrow:", type="primary", width="stretch",
                      disabled=live is not None, on_click=start, args=(s.mode,))
    buttons[1].button("Pause", icon=":material/pause:", width="stretch", disabled=not running,
                      on_click=_set_running, args=(False,))
    buttons[2].button("Resume", icon=":material/resume:", width="stretch",
                      disabled=running or live is None or done, on_click=_set_running, args=(True,))
    buttons[3].button("Reset", icon=":material/stop:", width="stretch", disabled=live is None,
                      on_click=common.reset_live)
    buttons[4].button("Run Again", icon=":material/refresh:", width="stretch", disabled=live is None,
                      on_click=_run_again, help="Repeat with a new random starting population")

    if live is None:
        operated, _ = common.evaluator().initial()
        st.markdown("**Initial timetable: press Start to improve it**")
        common.table(["Train", "Route", "Old time", "New time", "Old delay", "New delay"],
                     _timetable_rows(operated.journeys, {j.train.number: j.delay for j in operated.journeys}))
    else:
        st.fragment(_panel, run_every=SPEEDS[s.speed][0] if running else None)()
    if done:
        if len(live.optimizers) == 2:
            costs = {k: o.best_cost for k, o in live.optimizers.items()}
            if abs(costs["GA"] - costs["FA"]) < 1e-6:
                message = f"Both algorithms reached the same cost, {costs['GA']:.1f}, in this run."
            else:
                best = min(costs, key=costs.get)
                message = (f"In this single run, the {theme.FULL_NAMES[best]} found the cheaper timetable "
                           f"({costs['GA']:.1f} for GA, {costs['FA']:.1f} for FA).")
            st.success(message + " One run can be lucky, so the final verdict uses 30 runs of each algorithm.")
        common.next_page("animate", "Next: watch the optimized trains")
