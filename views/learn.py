"""UNDERSTAND HOW IT WORKS: short visual explanations for any reader."""
import streamlit as st

from simulation.experiment_runner import mean_history
from visualization import theme
from visualization.comparison_charts import convergence
from visualization.railway_map import time_distance

from . import common

_TRAIN_STYLE = """<style>
@keyframes east {0%,12% {transform:translateX(0)} 42%,100% {transform:translateX(580px)}}
@keyframes west {0%,50% {transform:translate(0,0)} 58% {transform:translate(-75px,-38px)} 90%,100% {transform:translate(-480px,-38px)}}
.east {animation:east 9s infinite} .west {animation:west 9s infinite}
@media (prefers-reduced-motion: reduce) {.east,.west {animation:none}}
</style>"""

_STYLE = f"""<style>
.flow {{display:flex; flex-wrap:wrap; align-items:stretch; gap:8px;}}
.flow .step {{flex:1 1 150px; background:{theme.CARD}; border:1px solid {theme.EDGE}; border-radius:14px; padding:14px;
  text-align:center; color:{theme.TEXT}; animation:pulse 7.5s infinite;}}
.flow .step .icon {{font-size:2rem;}} .flow .step b {{display:block; margin:4px 0;}}
.flow .step span {{color:{theme.MUTED}; font-size:.95rem;}}
.flow .arrow {{align-self:center; font-size:1.5rem; color:{theme.MUTED};}}
@keyframes pulse {{0%,18%,100% {{border-color:{theme.EDGE}; box-shadow:none}}
  6% {{border-color:{theme.GA}; box-shadow:0 0 18px rgba(51,140,237,.6)}}}}
@media (prefers-reduced-motion: reduce) {{.flow .step {{animation:none}}}}
</style>"""


def flow(steps: list[tuple[str, str, str]]) -> None:
    parts = []
    for i, (icon, title, text) in enumerate(steps):
        if i:
            parts.append('<div class="arrow">➜</div>')
        parts.append(f'<div class="step" style="animation-delay:{i * 1.5}s"><div class="icon">{icon}</div>'
                     f"<b>{title}</b><span>{text}</span></div>")
    st.html(_STYLE + f'<div class="flow">{"".join(parts)}</div>')


def _track_diagram() -> str:
    def train(x, number, colour, css):
        return (f'<g class="{css}"><rect x="{x}" y="66" width="62" height="24" rx="7" fill="{colour}" stroke="#fff"/>'
                f'<text x="{x + 31}" y="84" fill="#fff" font-size="16" font-weight="700" text-anchor="middle">'
                f"{number}</text></g>")
    return theme.svg_card(
            f'<svg viewBox="0 0 800 168">{_TRAIN_STYLE}'
            '<path d="M20 78 H780" stroke="#c5d0e0" stroke-width="5"/>'
            '<path d="M560 78 Q585 116 615 116 H715 Q745 116 770 78" fill="none" stroke="#c5d0e0" stroke-width="4"/>'
            f'<text x="130" y="40" fill="{theme.TEXT}" font-size="18" text-anchor="middle">Canacona</text>'
            f'<text x="660" y="40" fill="{theme.TEXT}" font-size="18" text-anchor="middle">Balli</text>'
            f'<text x="380" y="60" fill="{theme.MUTED}" font-size="15" text-anchor="middle">only one track here</text>'
            + train(110, 101, theme.GA, "east")
            + f'<g transform="translate(0,38)">{train(590, 102, "#a87d00", "west")}</g>'
            f'<text x="400" y="158" fill="{theme.MUTED}" font-size="15" text-anchor="middle">'
            "Train 102 waits on the station loop until Train 101 has cleared the track.</text></svg>",
            "Two trains want the same single track; one waits at the station")


def show() -> None:
    common.header("Understand How It Works", "The whole project in six short pictures.")
    config = common.current_config()
    weights = config.problem.weights
    evaluator = common.evaluator()
    operated, initial = evaluator.initial()

    st.subheader("A. What is the railway scheduling problem?", anchor=False)
    st.html(_track_diagram())
    st.markdown("Several trains need the same single track. If they leave at the wrong times, they must wait. "
                "**Our question: which departure times cause the least delay and waiting?**")

    st.subheader("B. What is the Genetic Algorithm?", anchor=False)
    flow([("📋", "Initial schedules", "Create many different timetables"),
          ("🏅", "Selection", "Choose the better timetables"),
          ("🔀", "Crossover", "Combine parts of two timetables"),
          ("🎲", "Mutation", "Change a few departures slightly"),
          ("✅", "Better schedule", "Keep the best and repeat")])

    st.subheader("C. What is the Firefly Algorithm?", anchor=False)
    flow([("📋", "Initial schedules", "Each timetable is one firefly"),
          ("💡", "Evaluate brightness", "Better timetable = brighter firefly"),
          ("✨", "Attract", "Dim fireflies fly towards brighter ones"),
          ("🎲", "Explore", "Add small random changes"),
          ("✅", "Update schedules", "Keep the brightest and repeat")])
    st.caption("The main difference: GA mixes pieces of good timetables. FA shifts every departure time gradually "
               "towards better timetables, and close fireflies attract more strongly than distant ones.")

    st.subheader("D. What is fitness?", anchor=False)
    st.markdown("Fitness is one number that says how bad a timetable is. We call it **scheduling cost**. "
                "Lower cost means a better timetable.")
    parts = [("Delay", "Minutes trains arrive late", weights.delay, initial.delay),
             ("Waiting", "Minutes trains stand waiting", weights.waiting, initial.waiting),
             ("Conflicts", "Trains needing the same track at once", weights.conflict, initial.conflicts),
             ("Completion", "Minutes until the last train arrives", weights.completion, initial.completion)]
    rows = [[f"<b>{n}</b>", t, f"{w:g}", f"{v}", f"{w * v:.1f}"] for n, t, w, v in parts]
    rows.append(["Scheduling cost", "", "", "", f"{evaluator.cost_of(initial):.1f}"])
    common.table(["Part", "Meaning", "Weight", "Initial timetable", "Weight × value"], rows, {2, 3, 4}, total_row=4)
    st.caption("Safety is stricter than cost. A train may enter a section only when it is free, so every timetable "
               "that GA or FA creates has zero conflicts.")

    found, verdict = common.experiment(), common.verdict()
    st.subheader("E. What is convergence?", anchor=False)
    st.markdown("Each iteration tries new timetables. The best cost falls quickly at first, then goes flat. "
                "**Flat means the algorithm has settled on its answer.**")
    if found:
        common.chart(convergence({k: list(mean_history(found, k)) for k in ("GA", "FA")},
                                 "Measured convergence, average of all runs", config.iterations), "l_conv")
    else:
        st.info("Run the experiments on the Performance Analysis page to see real convergence curves here.")

    st.subheader("F. What is the final result?", anchor=False)
    if verdict:
        best = verdict.best_metrics[verdict.best_source]
        left, right = st.columns(2)
        with left:
            common.chart(time_distance(operated, "Before: initial timetable"), "l_before",
                         f"Delay {initial.delay} min, waiting {initial.waiting} min.")
        with right:
            common.chart(time_distance(verdict.best_timetable, "After: optimized timetable"), "l_after",
                         f"Delay {best.delay} min, waiting {best.waiting} min.")
        st.markdown("Each line is a train. Yellow means waiting.")
    common.next_page("corridor", "Start the demonstration")
