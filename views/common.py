"""State and small building blocks shared by all pages."""
from dataclasses import replace
from html import escape

import pandas as pd
import streamlit as st

from algorithms.firefly_algorithm import FASettings
from algorithms.genetic_algorithm import GASettings
from algorithms.problem import Evaluator, Problem
from analysis.verdict import Verdict, judge
from railway.train_data import SCENARIOS, trains_for
from simulation.experiment_runner import Config, Experiment, load, run_experiment, save
from visualization import theme
from visualization.train_animation import HEIGHT, animation_html

DEFAULTS = {"scenario": "normal", "trains": None, "population": 30, "iterations": 80, "runs": 30,
            "ga": GASettings(), "fa": FASettings(), "window": (-10, 40), "speed": "Normal",
            "live": None, "running": False, "seed": 1, "experiments": {}, "pages": {}}


def init_state() -> None:
    for key, value in DEFAULTS.items():
        if key not in st.session_state:
            st.session_state[key] = value.copy() if isinstance(value, dict) else value


def reset_live() -> None:
    """A live run belongs to one set of conditions, so it is dropped when they change."""
    st.session_state.live = None
    st.session_state.running = False


def choose_scenario(key: str) -> None:
    st.session_state.scenario = key
    st.session_state.trains = None
    reset_live()


def current_config() -> Config:
    s = st.session_state
    scenario = SCENARIOS[s.scenario]
    customised = s.trains is not None and s.trains != scenario.trains
    early, late = s.window
    return Config(scenario.title + (" (customised)" if customised else ""),
                  Problem(s.trains if customised else scenario.trains, scenario.gap,
                          earliest=early, latest=late),
                  s.population, s.iterations, s.runs, s.ga, s.fa)


def current_trains():
    return current_config().problem.trains


def set_train_count(count: int) -> None:
    current = list(current_trains())[:count]
    for train in trains_for(SCENARIOS[st.session_state.scenario], 15):
        if len(current) < count and train.number not in {t.number for t in current}:
            current.append(train)
    st.session_state.trains = tuple(current)
    reset_live()


def evaluator() -> Evaluator:
    return Evaluator(current_config().problem)


def experiment() -> Experiment | None:
    """Completed experiment for the current conditions (this session or the database)."""
    config = current_config()
    store = st.session_state.experiments
    if config.fingerprint not in store:
        found = load(config)
        if found is None:
            return None
        store[config.fingerprint] = (found, judge(found))
    return store[config.fingerprint][0]


def verdict() -> Verdict | None:
    if experiment() is None:
        return None
    return st.session_state.experiments[current_config().fingerprint][1]


def all_results() -> list[tuple[Experiment, Verdict]]:
    """Completed standard scenarios that used the current algorithm settings."""
    current = current_config()
    results = []
    for scenario in SCENARIOS.values():
        config = replace(current, scenario=scenario.title,
                         problem=replace(current.problem, trains=scenario.trains, gap=scenario.gap))
        found = load(config)
        if found:
            results.append((found, judge(found)))
    return results


def run_now() -> None:
    """Run the full experiment with a visible progress bar, save it, refresh."""
    config = current_config()
    bar = st.progress(0.0, text="Starting experiments…")
    names = theme.FULL_NAMES
    result = run_experiment(config, lambda share, algorithm, run: bar.progress(
        share, text=f"Run {run} of {config.runs}: {names[algorithm]} finished"))
    save(result)
    st.session_state.experiments[config.fingerprint] = (result, judge(result))
    st.rerun()


def require_experiment() -> tuple[Experiment, Verdict]:
    """Return results, or offer to create them and stop the page."""
    found = experiment()
    if found is None:
        config = current_config()
        st.info(f"No results exist yet for these conditions ({config.scenario}, "
                f"{len(config.problem.trains)} trains). Run the experiments to create them.")
        if st.button(f"Run {config.runs} experiments per algorithm", type="primary", icon=":material/play_arrow:"):
            run_now()
        st.stop()
    return found, verdict()


def experiment_caption(found: Experiment) -> None:
    config = found.config
    left, right = st.columns([4, 1], vertical_alignment="center")
    left.caption(f"Measured results: {config.scenario}, {len(config.problem.trains)} trains, {config.runs} "
                 f"independent runs per algorithm, {config.budget:,} timetables tested per run. "
                 f"Completed {found.created}.")
    if right.button("Run again", icon=":material/refresh:", help="Repeat all experiments on this computer",
                    width="stretch"):
        run_now()


# --- Small visual pieces ----------------------------------------------------

def header(title: str, subtitle: str) -> None:
    st.title(title, anchor=False)
    st.markdown(f"##### :gray[{subtitle}]")


def kpi_row(items: list[tuple[str, str, str]]) -> None:
    """Cards of (label, value, note)."""
    cards = "".join(f'<div class="sr-card"><div class="sr-label">{escape(a)}</div>'
                    f'<div class="sr-value">{escape(str(b))}</div><div class="sr-note">{escape(c)}</div></div>'
                    for a, b, c in items)
    st.html(f'<div class="sr-grid">{cards}</div>')


def table(headers: list[str], rows: list[list[str]], numeric: set[int] = frozenset(), total_row: int = -1) -> None:
    """HTML table. Cells may contain markup, so callers escape user text."""
    head = "".join(f'<th class="{"num" if i in numeric else ""}">{h}</th>' for i, h in enumerate(headers))
    body = "".join(
        f'<tr class="{"total" if r == total_row else ""}">'
        + "".join(f'<td class="{"num" if i in numeric else ""}">{c}</td>' for i, c in enumerate(row)) + "</tr>"
        for r, row in enumerate(rows))
    st.html(f'<div class="sr-scroll"><table class="sr-table"><thead><tr>{head}</tr></thead>'
            f"<tbody>{body}</tbody></table></div>")


def animation(timetable, label: str, autoplay: bool = True) -> None:
    st.iframe(animation_html(timetable, label, autoplay), height=HEIGHT)


def chart(figure, key: str, note: str = "") -> None:
    st.plotly_chart(figure, key=key, theme=None, config={"displayModeBar": False})
    if note:
        st.caption(note)


def colour_timetable(frame: pd.DataFrame):
    """Green = better than the initial timetable, red = delay that remains."""
    good = f"background-color: {theme.rgba(theme.GOOD, .22)}; color: {theme.TEXT}"
    bad = f"background-color: {theme.rgba(theme.BAD, .24)}; color: {theme.TEXT}"
    blue = f"background-color: {theme.rgba(theme.GA, .20)}; color: {theme.TEXT}"

    def paint(row):
        colours = dict.fromkeys(row.index, "")
        if row["Departure change (min)"]:
            colours["Optimized departure"] = colours["Departure change (min)"] = blue
        if row["Delay (min)"] < row["Initial delay (min)"]:
            colours["Optimized arrival"] = good
        colours["Delay (min)"] = colours["Status"] = bad if row["Delay (min)"] else good
        return [colours[c] for c in row.index]

    return frame.style.apply(paint, axis=1).format({"Departure change (min)": "{:+d}"})


def show_timetable(frame: pd.DataFrame) -> None:
    short = {"Original departure": "Old dep.", "Optimized departure": "New dep.",
             "Departure change (min)": "Change", "Original arrival": "Old arr.", "Optimized arrival": "New arr.",
             "Initial delay (min)": "Old delay", "Delay (min)": "New delay", "Waiting (min)": "Waiting"}
    widths = {"Train": 46, "Name": 118, "Status": 92, "Departure change (min)": 62, "Waiting (min)": 60}
    st.dataframe(colour_timetable(frame), hide_index=True, height=38 + 35 * len(frame), column_config={
        c: st.column_config.Column(short.get(c, c), width=widths.get(c, 70), help=c) for c in frame.columns})
    st.caption("Blue: departure was changed. Green: better than the initial timetable, or on time. "
               "Red: delay that still remains. Times in minutes.")


def next_page(key: str, label: str) -> None:
    st.divider()
    if st.button(label, type="primary", icon=":material/arrow_forward:", key=f"next_{key}"):
        st.switch_page(st.session_state.pages[key])
