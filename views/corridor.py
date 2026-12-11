"""Step 1: the railway corridor."""
import streamlit as st

from railway.stations import STATIONS
from railway.track_network import SECTION_KM, SECTION_NAMES
from visualization.railway_map import geographic_map

from . import common


def show() -> None:
    common.header("Railway Corridor", "Six real stations joined by one single track. Trains run in both directions.")
    diagram, geography = st.tabs(["Live railway diagram", "Geographical map"])
    with diagram:
        st.markdown("These trains follow the **initial timetable**, before any optimization. "
                    "Look for yellow trains: they are waiting for the track to clear.")
        common.animation(common.evaluator().timetable(), "Initial timetable (fictional trains)")
    with geography:
        common.chart(geographic_map(), "map",
                     "Stations are at their published coordinates. Straight lines join them; the real track curves. "
                     "This map needs internet. The live railway diagram works without it.")
    left, right = st.columns(2)
    with left:
        st.subheader("Stations, south to north", anchor=False)
        common.table(["Station", "State", "Code", "From Karwar"],
                     [[s.name, s.state, s.code, f"{s.km:.1f} km"] for s in STATIONS], {3})
    with right:
        st.subheader("Single-track sections", anchor=False)
        common.table(["Section", "Length"], [[n, f"{k:.1f} km"] for n, k in zip(SECTION_NAMES, SECTION_KM)], {1})
        st.info("**The main rule:** only one train may be inside a section at a time. "
                "Trains can wait or pass each other only at stations.")
    st.caption("Distances are approximate.")
    common.next_page("timetable", "Next: see the initial timetable")
