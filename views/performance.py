"""Step 5: comparison of 30 independent runs per algorithm."""
import pandas as pd
import streamlit as st

from analysis.metrics import METRIC_LABELS, improvement_text
from analysis.statistics import ALPHA, SUCCESS_MARGIN, format_p, interpret, mann_whitney, summary_table
from simulation.experiment_runner import history_table, mean_history
from visualization.comparison_charts import average_performance, bars, convergence, run_spread

from . import common


def comparison_rows(verdict) -> list[list[str]]:
    """Initial vs best GA vs best FA, with the better algorithm highlighted."""
    rows = []
    for key, label in METRIC_LABELS.items():
        digits = 1 if key == "cost" else 0
        if key == "cost":
            start, values = verdict.initial_cost, verdict.best_costs
        else:
            start = getattr(verdict.initial, key)
            values = {k: getattr(m, key) for k, m in verdict.best_metrics.items()}
        cells = []
        for k, other in (("GA", "FA"), ("FA", "GA")):
            text = f"{values[k]:.{digits}f}"
            cells.append(f'<span class="sr-best">{text}</span>' if values[k] < values[other] - 1e-9 else text)
        rows.append([label, f"{start:.{digits}f}", *cells,
                     improvement_text(start, values["GA"]), improvement_text(start, values["FA"])])
    return rows


def show() -> None:
    common.header("Performance Analysis", "Same trains, same safety rules, same cost formula, same number of tests.")
    experiment, verdict = common.require_experiment()
    common.experiment_caption(experiment)
    runs, config = experiment.runs, experiment.config

    st.subheader("Before and after", anchor=False)
    common.table(["Metric", "Initial", "GA (best run)", "FA (best run)", "GA change", "FA change"],
                 comparison_rows(verdict), {1, 2, 3, 4, 5})
    st.caption("Green marks the better algorithm; no mark means a tie. Initial conflicts are counted in the printed "
               "plan. They also add to the initial cost, so the cost drop includes removing conflicts.")

    st.subheader("Charts", anchor=False)
    common.chart(convergence({k: list(mean_history(experiment, k)) for k in ("GA", "FA")},
                             f"Average convergence over {config.runs} runs", config.iterations), "p_convergence",
                 "How quickly each algorithm improves the timetable. Lower is better.")
    means = {k: runs[runs["algorithm"] == k].mean(numeric_only=True) for k in ("GA", "FA")}
    left, right = st.columns(2)
    with left:
        common.chart(bars({"Initial": verdict.initial.delay, "GA": verdict.best_metrics["GA"].delay,
                           "FA": verdict.best_metrics["FA"].delay}, "Total delay: initial vs optimized", "Minutes"),
                     "p_delay", "Minutes that trains arrive late, best run of each algorithm.")
        common.chart(bars({k: means[k]["seconds"] for k in means}, "Average execution time", "Seconds", 2), "p_time",
                     "Time for one complete run on this computer.")
        common.chart(average_performance(runs), "p_average",
                     "Average result of all runs. Whiskers show the standard deviation.")
    with right:
        common.chart(bars({"Initial": verdict.initial.waiting, "GA": verdict.best_metrics["GA"].waiting,
                           "FA": verdict.best_metrics["FA"].waiting}, "Waiting time: initial vs optimized", "Minutes"),
                     "p_waiting", "Minutes that trains stand waiting at stations, best run of each algorithm.")
        common.chart(bars({"Initial": verdict.initial_cost, "GA": means["GA"]["cost"], "FA": means["FA"]["cost"]},
                          "Fitness: average final scheduling cost", "Cost (lower is better)", 1), "p_fitness",
                     "The single number both algorithms try to reduce, averaged over all runs.")
        common.chart(run_spread(runs), "p_spread", "Dots close together mean the algorithm is consistent.")

    st.subheader("Statistics for the final scheduling cost", anchor=False)
    summary = summary_table(runs)
    left, right = st.columns(2)
    with left:
        common.table(["Measure", "GA", "FA"],
                     [[name, f"{row['GA']:.2f}", f"{row['FA']:.2f}"] for name, row in summary.iterrows()], {1, 2})
        st.caption(f"Success means a run ended within {SUCCESS_MARGIN:.0%} of the best cost found by either algorithm. "
                   "Every final timetable passed the safety check.")
    with right:
        test = verdict.test
        rows = [["Mann–Whitney U", f"{test.statistic:.1f}"], ["P-value", format_p(test.p_value)],
                ["Significance level", f"{ALPHA}"],
                ["Chance that a GA run beats an FA run", f"{test.ga_better_chance:.0%}"]]
        for column, label in (("delay", "Delay only"), ("waiting", "Waiting only")):
            extra = mann_whitney(runs.loc[runs["algorithm"] == "GA", column],
                                 runs.loc[runs["algorithm"] == "FA", column])
            rows.append([f"{label}: p-value (extra information)", format_p(extra.p_value)])
        common.table(["Mann–Whitney U test", "Result"], rows, {1})
        st.info(interpret(test, config.runs))

    with st.expander("All independent runs"):
        st.dataframe(runs.rename(columns={
            "algorithm": "Algorithm", "run": "Run", "seed": "Seed", "cost": "Cost", "delay": "Delay (min)",
            "waiting": "Waiting (min)", "conflicts": "Conflicts", "completion": "Completion (min)",
            "seconds": "Time (s)", "evaluations": "Evaluations", "converged_at": "Converged at iteration",
            "safe": "Safe"}), hide_index=True)
    with st.expander("Experiment history"):
        history: pd.DataFrame = history_table()
        st.dataframe(history, hide_index=True)
    common.next_page("verdict", "Next: see the final verdict")
