"""Repeated independent experiments and their SQLite history."""
import hashlib
import json
import sqlite3
from contextlib import closing
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

from algorithms.firefly_algorithm import FASettings, FireflyAlgorithm
from algorithms.genetic_algorithm import GASettings, GeneticAlgorithm
from algorithms.problem import Evaluator, Problem
from railway.schedule_validator import is_safe

DATABASE = Path(__file__).resolve().parents[1] / "data" / "experiment_history.db"
# Different seeds per algorithm keep the samples independent (needed by Mann-Whitney).
SEED_START = {"GA": 1000, "FA": 2000}


@dataclass(frozen=True)
class Config:
    """Everything that defines an experiment. Equal for GA and FA except their own settings."""
    scenario: str
    problem: Problem
    population: int = 30
    iterations: int = 80
    runs: int = 30
    ga: GASettings = field(default_factory=GASettings)
    fa: FASettings = field(default_factory=FASettings)

    @property
    def budget(self) -> int:
        """Function evaluations allowed per run, the same for both algorithms."""
        return self.population * (self.iterations + 1)

    @property
    def fingerprint(self) -> str:
        text = json.dumps(asdict(self), sort_keys=True)
        return hashlib.sha256(text.encode()).hexdigest()[:16]


@dataclass
class Experiment:
    config: Config
    runs: pd.DataFrame  # one row per algorithm and run
    solutions: dict[str, list[list[int]]]  # best departure changes of every run
    histories: dict[str, list[list[float]]]  # best cost after every iteration
    created: str

    def best_run(self, algorithm: str | None = None) -> pd.Series:
        """Cheapest SAFE result of one algorithm, or of both together."""
        rows = self.runs[self.runs["safe"]]
        if algorithm:
            rows = rows[rows["algorithm"] == algorithm]
        return rows.sort_values(["cost", "delay", "waiting", "run"]).iloc[0]

    def best_solution(self, algorithm: str | None = None) -> tuple[str, list[int]]:
        row = self.best_run(algorithm)
        return row["algorithm"], self.solutions[row["algorithm"]][int(row["run"]) - 1]


def run_once(config: Config, algorithm: str, run: int) -> tuple[dict, list[int], list[float]]:
    seed = SEED_START[algorithm] + run
    cls, settings = {"GA": (GeneticAlgorithm, config.ga),
                     "FA": (FireflyAlgorithm, config.fa)}[algorithm]
    result = cls(config.problem, config.population, config.iterations, seed, settings).run()
    timetable = result.evaluator.timetable(result.best)
    metrics = result.evaluator.metrics(timetable)
    row = {"algorithm": algorithm, "run": run, "seed": seed, "cost": round(result.best_cost, 4),
           **metrics.as_dict(), "seconds": result.seconds, "evaluations": result.evaluations,
           "converged_at": result.converged_at, "safe": is_safe(timetable)}
    return row, [int(x) for x in result.best], [round(float(h), 4) for h in result.history]


def run_experiment(config: Config, on_progress=None) -> Experiment:
    """Run GA and FA in turn, so background load on the computer affects both alike."""
    rows, solutions, histories = [], {"GA": [], "FA": []}, {"GA": [], "FA": []}
    total = 2 * config.runs
    for run in range(1, config.runs + 1):
        order = ("GA", "FA") if run % 2 else ("FA", "GA")
        for algorithm in order:
            row, solution, history = run_once(config, algorithm, run)
            rows.append(row)
            solutions[algorithm].append(solution)
            histories[algorithm].append(history)
            if on_progress:
                on_progress(len(rows) / total, algorithm, run)
    runs = pd.DataFrame(rows).sort_values(["algorithm", "run"], ascending=[False, True])
    return Experiment(config, runs.reset_index(drop=True), solutions, histories,
                      datetime.now().strftime("%Y-%m-%d %H:%M"))


def mean_history(experiment: Experiment, algorithm: str) -> np.ndarray:
    return np.mean(experiment.histories[algorithm], axis=0)


# --- History database -------------------------------------------------------

def _connect(path: Path) -> sqlite3.Connection:
    path.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(path)
    db.execute("""CREATE TABLE IF NOT EXISTS experiments (
        id INTEGER PRIMARY KEY, created TEXT, scenario TEXT, fingerprint TEXT,
        config TEXT, runs TEXT, solutions TEXT, histories TEXT)""")
    return db


def save(experiment: Experiment, path: Path = DATABASE) -> None:
    config = experiment.config
    with closing(_connect(path)) as db, db:
        db.execute(
            "INSERT INTO experiments (created, scenario, fingerprint, config, runs, solutions, histories)"
            " VALUES (?, ?, ?, ?, ?, ?, ?)",
            (experiment.created, config.scenario, config.fingerprint, json.dumps(asdict(config)),
             experiment.runs.to_json(orient="records", double_precision=10),
             json.dumps(experiment.solutions), json.dumps(experiment.histories)))


def load(config: Config, path: Path = DATABASE) -> Experiment | None:
    """Latest saved experiment with EXACTLY these conditions, or None."""
    with closing(_connect(path)) as db:
        row = db.execute("SELECT created, runs, solutions, histories FROM experiments "
                         "WHERE fingerprint = ? ORDER BY id DESC LIMIT 1",
                         (config.fingerprint,)).fetchone()
    if row is None:
        return None
    return Experiment(config, pd.DataFrame(json.loads(row[1])), json.loads(row[2]),
                      json.loads(row[3]), row[0])


def history_table(path: Path = DATABASE) -> pd.DataFrame:
    with closing(_connect(path)) as db:
        rows = db.execute("SELECT created, scenario, config, runs FROM experiments "
                          "ORDER BY id DESC").fetchall()
    table = []
    for created, scenario, config, runs in rows:
        config, frame = json.loads(config), pd.DataFrame(json.loads(runs))
        means = frame.groupby("algorithm")["cost"].mean()
        table.append({"Date": created, "Scenario": scenario,
                      "Trains": len(config["problem"]["trains"]), "Runs each": config["runs"],
                      "GA average cost": round(means["GA"], 1),
                      "FA average cost": round(means["FA"], 1)})
    return pd.DataFrame(table)


def evaluator_for(config: Config) -> Evaluator:
    return Evaluator(config.problem)
