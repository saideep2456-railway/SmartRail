"""Runs all three scenarios (30 runs per algorithm) and saves the results.

Fills data/experiment_history.db, so the application opens with real results,
and writes readable copies to sample_results/.
Run from the project folder:  python tools/run_all_experiments.py
"""
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from algorithms.problem import Problem  # noqa: E402
from analysis.metrics import timetable_frame  # noqa: E402
from analysis.verdict import judge, scenario_rows  # noqa: E402
from railway.train_data import SCENARIOS  # noqa: E402
from reports.pdf_generator import academic_pdf, comparison_pdf  # noqa: E402
from simulation.experiment_runner import Config, run_experiment, save  # noqa: E402

if __name__ == "__main__":
    folder = ROOT / "sample_results"
    folder.mkdir(exist_ok=True)
    results = {}
    for key, scenario in SCENARIOS.items():
        experiment = run_experiment(Config(scenario.title, Problem(scenario.trains, scenario.gap)))
        save(experiment)
        verdict = judge(experiment)
        experiment.runs.to_csv(folder / f"{key}_all_runs.csv", index=False, encoding="utf-8-sig")
        timetable_frame(verdict.best_timetable, verdict.initial_timetable).to_csv(
            folder / f"{key}_best_timetable.csv", index=False, encoding="utf-8-sig")
        (folder / f"{key}_performance_comparison.pdf").write_bytes(comparison_pdf(experiment, verdict))
        results[key] = (experiment, verdict)
        print(f"{scenario.title}: {verdict.title}. {verdict.reason}", flush=True)
    for key, (experiment, verdict) in results.items():
        (folder / f"{key}_academic_report.pdf").write_bytes(
            academic_pdf(experiment, verdict, {}, list(results.values())))
    headers, rows = scenario_rows(list(results.values()))
    table = pd.DataFrame(rows, columns=headers)
    table.to_csv(folder / "summary.csv", index=False, encoding="utf-8-sig")
    print(table.to_string(index=False))
