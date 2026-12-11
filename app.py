"""SmartRail: Genetic Algorithm vs Firefly Algorithm for train scheduling.

Start with:  streamlit run app.py
"""
import streamlit as st

from railway.train_data import SCENARIOS
from views import (animate, common, corridor, home, learn, live, performance, report, settings, timetable,
                   verdict)
from visualization import theme

st.set_page_config(page_title="SmartRail – Railway Optimization Simulator", page_icon="🚆", layout="wide")
st.html(theme.CSS)
common.init_state()


def page(module, title: str, icon: str, path: str, default: bool = False):
    return st.Page(module.show, title=title, icon=f":material/{icon}:", url_path=path, default=default)


pages = {
    "home": page(home, "Control Centre", "dashboard", "home", default=True),
    "corridor": page(corridor, "1. Railway Corridor", "map", "corridor"),
    "timetable": page(timetable, "2. Initial Timetable", "schedule", "timetable"),
    "live": page(live, "3. Live Optimization", "bolt", "live"),
    "animate": page(animate, "4. Train Animation", "train", "animation"),
    "performance": page(performance, "5. Performance Analysis", "bar_chart", "performance"),
    "verdict": page(verdict, "6. Optimized Solution & Final Verdict", "trophy", "verdict"),
    "learn": page(learn, "Understand How It Works", "school", "learn"),
    "report": page(report, "Report & Export", "picture_as_pdf", "report"),
    "settings": page(settings, "Settings", "tune", "settings"),
}
st.session_state.pages = pages
selected = st.navigation({
    "SMARTRAIL": [pages["home"]],
    "Demonstration": [pages[k] for k in ("corridor", "timetable", "live", "animate", "performance", "verdict")],
    "More": [pages[k] for k in ("learn", "report", "settings")],
}, expanded=True)

with st.sidebar:
    st.markdown("**Choose a scenario**")
    for key, scenario in SCENARIOS.items():
        active = st.session_state.scenario == key
        st.button(f"{scenario.title} ({len(scenario.trains)} trains)", key=f"scenario_{key}", width="stretch",
                  type="primary" if active else "secondary", help=scenario.summary,
                  on_click=common.choose_scenario, args=(key,))
    if common.current_config().scenario.endswith("(customised)"):
        st.caption("Using your own train list from Settings.")
    st.caption("Stations are real. All trains and times are fictional experimental data.")

selected.run()
