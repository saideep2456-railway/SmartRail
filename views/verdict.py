"""Step 6: optimized solution, automatic winner and final verdict."""
import streamlit as st

from analysis.metrics import METRIC_LABELS, improvement_text, timetable_frame
from analysis.verdict import INCONCLUSIVE, MINIMUM_GAP, NAMES, conclusion, explanation, scenario_rows, strengths
from reports.pdf_generator import comparison_pdf
from simulation.experiment_runner import mean_history
from visualization import theme
from visualization.comparison_charts import bars, convergence, score_chart
from visualization.railway_map import time_distance

from . import common


def _banner(verdict) -> None:
    if verdict.winner:
        colours = {"GA": "#1757ac, #2370cd", "FA": "#00604f, #008a70"}[verdict.winner]
        reasons = "".join(f"<li>{line}</li>" for line in strengths(verdict, verdict.winner))
        body = (f'<div>🏆 WINNING ALGORITHM</div><div class="big">{verdict.title}</div>'
                f"<div>{verdict.reason}</div><ul>{reasons}</ul>")
    else:
        colours = "#33435f, #465a7d"
        good = "".join(f"<li><b>{NAMES[k]}:</b> {'; '.join(strengths(verdict, k)) or 'no clear advantage'}</li>"
                       for k in NAMES)
        body = (f'<div>⚖️ RESULT</div><div class="big">{verdict.title}</div><div>{INCONCLUSIVE}</div>'
                f"<div>{verdict.reason}</div><ul>{good}</ul>")
    st.html(f'<div class="sr-winner" style="background:linear-gradient(120deg,{colours})">{body}</div>')


def _scores(verdict) -> None:
    rows = []
    for m in verdict.metrics:
        digits = 2 if m.unit == "s" else 1
        winner = "Tie" if m.winner == "Tie" else f'<span class="sr-best">{m.winner}</span>'
        points = [f"{m.ga_score:.1f}", f"{m.fa_score:.1f}"] if m.weight else ["–", "–"]
        rows.append([m.label + (f" ({m.unit})" if m.unit and m.unit != "cost" else ""),
                     f"{m.weight:.0%}" if m.weight else "not scored",
                     f"{m.ga:.{digits}f}", f"{m.fa:.{digits}f}", *points, winner])
    overall = {True: "GA", False: "FA"}[verdict.scores["GA"] > verdict.scores["FA"]]
    rows.append(["Overall score", "100%", "", "", f"{verdict.scores['GA']:.1f}", f"{verdict.scores['FA']:.1f}",
                 f"{overall} leads"])
    common.table(["Metric (average of all runs, lower is better)", "Weight", "GA", "FA", "GA points", "FA points",
                  "Better"], rows, {1, 2, 3, 4, 5}, total_row=len(rows) - 1)
    with st.expander("How is the score calculated?"):
        st.markdown(f"""
**Points for one metric** = 100 × (better value + c) ÷ (own value + c). The better algorithm gets 100 points.

**Overall score** = 35% delay + 25% waiting + 15% completion + 10% execution time + 15% consistency.

- Every metric becomes points first, so minutes and seconds are never mixed.
- c is 1 (0 for execution time). It only prevents division by zero.
- Consistency is the standard deviation of the final cost over all runs.
- Safety is not scored. An algorithm with an unsafe timetable cannot win.
- A winner needs a lead of at least {MINIMUM_GAP:.0f} point **and** a significantly lower cost in the
  Mann–Whitney test. Otherwise the result is reported as inconclusive.
- Metrics within 1% of each other count as a tie.
""")


def _before_after(verdict) -> None:
    best = verdict.best_metrics[verdict.best_source]
    cards = []
    for key, label in METRIC_LABELS.items():
        before = verdict.initial_cost if key == "cost" else getattr(verdict.initial, key)
        after = verdict.best_costs[verdict.best_source] if key == "cost" else getattr(best, key)
        cards.append((label, f"{before:.0f} → {after:.0f}", improvement_text(before, after)))
    common.kpi_row(cards)
    st.caption("Improvement (%) = (initial − optimized) ÷ initial × 100")


def show() -> None:
    common.header("Optimized Solution & Final Verdict", "Decided automatically from measured results.")
    experiment, verdict = common.require_experiment()
    common.experiment_caption(experiment)
    _banner(verdict)

    source = "both algorithms" if verdict.best_tied else f"the {NAMES[verdict.best_source]}"
    st.subheader("Initial vs optimized performance", anchor=False)
    st.markdown(f"Best feasible timetable, found by **{source}**:")
    _before_after(verdict)

    if st.button("VIEW BEST OPTIMIZED RAILWAY SIMULATION", type="primary", icon=":material/train:", width="stretch"):
        st.session_state.show_best = not st.session_state.get("show_best", False)
    if st.session_state.get("show_best"):
        common.animation(verdict.best_timetable, "Best feasible schedule obtained from the comparative experiments.")

    st.subheader("Optimized timetables", anchor=False)
    names = {"Best overall": verdict.best_timetable, "Genetic Algorithm": verdict.timetables["GA"],
             "Firefly Algorithm": verdict.timetables["FA"], "Initial": verdict.initial_timetable}
    for tab, (name, timetable) in zip(st.tabs(list(names)), names.items()):
        with tab:
            common.show_timetable(timetable_frame(timetable, verdict.initial_timetable))
    left, right = st.columns(2)
    with left:
        common.chart(time_distance(verdict.initial_timetable, "Initial timetable, operated safely"), "v_before")
    with right:
        common.chart(time_distance(verdict.best_timetable, "Final optimized railway schedule"), "v_after")
    st.caption("Yellow lines show trains waiting at stations. The optimized schedule has far less yellow."
               if verdict.best_timetable.waiting < verdict.initial_timetable.waiting / 2
               else "Yellow lines show trains waiting at stations.")

    st.subheader("Who won each metric?", anchor=False)
    _scores(verdict)
    common.chart(score_chart(verdict), "v_score")
    runs = experiment.runs
    means = {k: runs[runs["algorithm"] == k].mean(numeric_only=True) for k in NAMES}
    left, right = st.columns(2)
    with left:
        common.chart(convergence({k: list(mean_history(experiment, k)) for k in NAMES}, "Average convergence",
                                 experiment.config.iterations), "v_conv")
        common.chart(bars({"Initial": verdict.initial.waiting, **{k: means[k]["waiting"] for k in NAMES}},
                          "Average waiting time", "Minutes", 1), "v_wait")
    with right:
        common.chart(bars({"Initial": verdict.initial.delay, **{k: means[k]["delay"] for k in NAMES}},
                          "Average total delay", "Minutes", 1), "v_delay")
        common.chart(bars({k: means[k]["seconds"] for k in NAMES}, "Average execution time", "Seconds", 2), "v_time")

    st.subheader("The result in simple English", anchor=False)
    answers = explanation(experiment, verdict)
    st.html('<div class="sr-grid" style="grid-template-columns:repeat(auto-fit,minmax(330px,1fr))">' + "".join(
        f'<div class="sr-card" style="border-left:4px solid {theme.GA}"><h4>{q}</h4><p>{a}</p></div>'
        for q, a in answers) + "</div>")
    results = common.all_results()
    if len(results) > 1:
        st.subheader("Is the result the same in every scenario?", anchor=False)
        headers, rows = scenario_rows(results)
        common.table(headers, rows, {1, 2, 3, 4, 5, 6, 7, 8})
        st.caption("Delay and waiting (minutes): initial timetable → best optimized timetable. Costs are averages of "
                   "all runs.")
    with st.expander("Academic conclusion for the AAT report"):
        for paragraph in conclusion(experiment, verdict):
            st.markdown(paragraph)

    st.subheader("Export", anchor=False)
    columns = st.columns(3)
    columns[0].download_button(
        "Optimized timetable (CSV)", on_click="ignore", width="stretch", icon=":material/download:",
        data=timetable_frame(verdict.best_timetable, verdict.initial_timetable).to_csv(index=False).encode("utf-8-sig"),
        file_name="smartrail_optimized_timetable.csv", mime="text/csv")
    columns[1].download_button(
        "Experiment results (CSV)", on_click="ignore", width="stretch", icon=":material/download:",
        data=runs.to_csv(index=False).encode("utf-8-sig"), file_name="smartrail_experiment_results.csv",
        mime="text/csv")
    columns[2].download_button(
        "Performance comparison (PDF)", on_click="ignore", width="stretch", icon=":material/picture_as_pdf:",
        data=lambda: comparison_pdf(experiment, verdict), file_name="smartrail_performance_comparison.pdf",
        mime="application/pdf")
    common.next_page("report", "Next: create the academic report")
