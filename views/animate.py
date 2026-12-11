"""Step 4: trains running on the optimized timetable."""
import streamlit as st

from visualization.railway_map import time_distance

from . import common


def available() -> dict:
    """Timetables that really exist for the current conditions."""
    options = {}
    verdict = common.verdict()
    if verdict:
        options["Best timetable"] = (verdict.best_timetable,
                                     "Best feasible schedule obtained from the comparative experiments.")
    live = st.session_state.live
    for key, name in (("GA", "Genetic Algorithm"), ("FA", "Firefly Algorithm")):
        if live and live.finished and key in live.optimizers:
            options[name] = (live.best_timetable(key), f"{name}: best timetable from your live run")
        elif verdict:
            options[name] = (verdict.timetables[key], f"{name}: best timetable from the experiments")
    options["Initial timetable"] = (common.evaluator().timetable(), "Initial timetable, before optimization")
    return options


def show() -> None:
    common.header("Train Animation", "Every train follows its calculated timetable. Drag the slider to any time.")
    options = available()
    if len(options) == 1:
        st.info("Only the initial timetable exists for these conditions. Run Live Optimization first to see "
                "optimized trains.")
    choice = st.segmented_control("Timetable to show", list(options), default=next(iter(options)), required=True)
    timetable, label = options.get(choice) or next(iter(options.values()))
    common.kpi_row([
        ("Trains on time", f"{sum(j.delay == 0 for j in timetable.journeys)} of {len(timetable.journeys)}",
         "against the original plan"),
        ("Total delay", f"{timetable.delay} min", "all trains together"),
        ("Waiting time", f"{timetable.waiting} min", "all trains together"),
    ])
    common.animation(timetable, label)
    common.chart(time_distance(timetable, "The same timetable on one page"), "animation_diagram",
                 "Lines cross only at stations, so trains never meet on single track. Yellow shows waiting.")
    common.next_page("performance", "Next: compare the algorithms")
