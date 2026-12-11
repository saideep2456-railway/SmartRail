"""Opens every page of the real application and presses the main buttons."""
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from algorithms.problem import Problem
from railway.train_data import SCENARIOS
from simulation import experiment_runner
from simulation.experiment_runner import Config, run_experiment

APP = str(Path(__file__).resolve().parents[1] / "app.py")
MODULES = ["home", "corridor", "timetable", "live", "animate", "performance", "verdict", "learn", "report", "settings"]
SCRIPT = """
import streamlit as st
from views import common, {name}
common.init_state()
st.session_state.pages = {{k: st.Page({name}.show, title=k, url_path=k) for k in {names}}}
{name}.show()
"""


@pytest.fixture(scope="module")
def small_experiment():
    scenario = SCENARIOS["normal"]
    config = Config(scenario.title, Problem(scenario.trains, scenario.gap), population=10, iterations=20, runs=5)
    return config, run_experiment(config)


def open_page(name, small_experiment=None):
    # The "Next" button needs real navigation, which this single-page harness does not have.
    app = AppTest.from_string(SCRIPT.format(name=name, names=MODULES), default_timeout=60)
    if small_experiment:
        from analysis.verdict import judge
        config, result = small_experiment
        app.session_state["population"], app.session_state["iterations"] = 10, 20
        app.session_state["runs"] = 5
        app.session_state["experiments"] = {config.fingerprint: (result, judge(result))}
    return app


def test_application_starts_and_scenarios_switch():
    app = AppTest.from_file(APP, default_timeout=60).run()
    assert not app.exception
    for key in SCENARIOS:
        app.button(key=f"scenario_{key}").click().run()
        assert not app.exception and app.session_state["scenario"] == key


@pytest.mark.parametrize("name", [m for m in MODULES if m not in ("home", "report", "verdict")])
def test_page_opens(name, small_experiment):
    app = open_page(name, small_experiment).run()
    assert not app.exception


def test_live_controls(small_experiment):
    app = open_page("live", small_experiment).run()

    def press(label):
        next(b for b in app.button if b.label == label).click().run()
        assert not app.exception

    press("Start")
    live = app.session_state["live"]
    assert app.session_state["running"] and live.iteration > 0
    press("Pause")
    paused_at = live.iteration
    app.run()
    assert live.iteration == paused_at and not app.session_state["running"]
    press("Resume")
    assert app.session_state["live"].iteration > paused_at
    press("Run Again")
    assert app.session_state["seed"] == 2
    press("Reset")
    assert app.session_state["live"] is None


def test_history_path_is_inside_the_project():
    assert experiment_runner.DATABASE.parent.name == "data"
