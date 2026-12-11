"""Algorithms, statistics, verdict and reports."""
from itertools import product

import numpy as np
import pytest
from scipy.stats import mannwhitneyu

from algorithms.firefly_algorithm import FASettings, FireflyAlgorithm
from algorithms.genetic_algorithm import GASettings, GeneticAlgorithm
from algorithms.problem import Evaluator, Problem
from analysis.metrics import improvement, improvement_text, timetable_frame
from analysis.statistics import RankTest, describe, interpret, mann_whitney, success_rate
from analysis.verdict import conclusion, decide, explanation, judge, metric_winner, normalized_scores
from railway.schedule_validator import is_safe
from railway.train_data import SCENARIOS, Train
from reports.pdf_generator import academic_pdf, comparison_pdf
from simulation.experiment_runner import Config, history_table, load, run_experiment, save
from simulation.simulation_engine import LiveSimulation
from visualization import comparison_charts, railway_map
from visualization.train_animation import animation_html

NORMAL = Problem(SCENARIOS["normal"].trains, SCENARIOS["normal"].gap)
BOTH = pytest.mark.parametrize("algorithm", [GeneticAlgorithm, FireflyAlgorithm], ids=["GA", "FA"])


@pytest.fixture(scope="module")
def experiment():
    return run_experiment(Config("Test", NORMAL, population=12, iterations=10, runs=4))


@BOTH
def test_improves_and_never_gets_worse(algorithm):
    result = algorithm(NORMAL, 20, 40, seed=3).run()
    assert result.best_cost < Evaluator(NORMAL).cost([0] * 6)
    assert all(b <= a for a, b in zip(result.history, result.history[1:]))
    assert is_safe(result.evaluator.timetable(result.best))


@BOTH
def test_budget_bounds_and_integer_solutions(algorithm):
    optimizer = algorithm(NORMAL, 15, 12, seed=5)
    while not optimizer.finished:
        optimizer.step()
        assert np.issubdtype(optimizer.population.dtype, np.integer)
        assert optimizer.population.min() >= NORMAL.earliest and optimizer.population.max() <= NORMAL.latest
        # Stored costs always belong to the stored schedules.
        assert np.allclose(optimizer.costs, [optimizer.evaluator.cost(x) for x in optimizer.population])
    assert optimizer.evaluations == 15 * 13 and len(optimizer.history) == 13


@BOTH
def test_same_seed_gives_same_result(algorithm):
    a, b = (algorithm(NORMAL, 15, 10, seed=8).run() for _ in range(2))
    assert a.history == b.history and (a.best == b.best).all()
    assert algorithm(NORMAL, 15, 10, seed=9).run().history != a.history


@BOTH
def test_finds_the_true_optimum_of_a_small_problem(algorithm):
    problem = Problem(NORMAL.trains[:2], 2, earliest=-5, latest=25)
    evaluator = Evaluator(problem)
    optimum = min(evaluator.cost(x) for x in product(range(-5, 26), repeat=2))
    assert algorithm(problem, 20, 40, seed=1).run().best_cost == pytest.approx(optimum)


def test_both_use_the_same_objective():
    evaluator = Evaluator(NORMAL)
    for seed in range(20):
        shifts = np.random.default_rng(seed).integers(-10, 41, 6)
        metrics = evaluator.metrics(evaluator.timetable(shifts))
        assert metrics.conflicts == 0
        w = NORMAL.weights
        by_hand = w.delay * metrics.delay + w.waiting * metrics.waiting + w.completion * metrics.completion
        assert evaluator.cost(shifts) == pytest.approx(by_hand) == pytest.approx(evaluator.cost_of(metrics))


def test_ga_operators():
    ga = GeneticAlgorithm(NORMAL, 10, 5, 1, GASettings(crossover=1.0, mutation=0.0))
    mother, father = np.zeros(6, int), np.full(6, 9)
    one, two = ga.crossover(mother, father)
    assert set(one) <= {0, 9} and (one + two == 9).all()
    assert (ga.mutate(one) == one).all()


def test_fa_operators():
    fa = FireflyAlgorithm(NORMAL, 10, 5, 1, FASettings())
    a, b = np.full(6, NORMAL.earliest), np.full(6, NORMAL.latest)
    assert fa.distance(a, a) == 0 and fa.distance(a, b) == pytest.approx(1)
    assert fa.attractiveness(0) == fa.settings.beta > fa.attractiveness(0.5) > fa.attractiveness(1)
    assert fa.brightness(np.array([10.0]))[0] > fa.brightness(np.array([20.0]))[0]
    rounded = np.mean([fa.to_schedule(np.full(6, 4.3)) for _ in range(4000)])
    assert rounded == pytest.approx(4.3, abs=0.02)  # unbiased rounding


def test_improvement_formula_handles_zero():
    assert improvement(100, 75) == 25 and improvement(50, 60) == -20
    assert improvement(0, 0) == 0 and improvement(0, 5) is None
    assert improvement_text(0, 5).startswith("n/a")


def test_statistics():
    d = describe([1, 2, 3, 4])
    assert d["Mean"] == 2.5 and d["Variance"] == pytest.approx(5 / 3)
    assert success_rate([100, 104, 120, 106], 100) == 50
    a, b = [1, 2, 3, 4, 5, 6], [5, 6, 7, 8, 9, 10]
    expected = mannwhitneyu(a, b, alternative="two-sided")
    result = mann_whitney(a, b)
    assert (result.statistic, result.p_value) == (expected.statistic, expected.pvalue)
    assert result.ga_better_chance > 0.9
    same = mann_whitney([5, 5, 5], [5, 5, 5])
    assert same.p_value == 1 and not same.significant and "NOT" in interpret(same, 3)


def test_winner_rules():
    strong_ga, strong_fa = RankTest(0, 0.001, 0.05, 0.9), RankTest(0, 0.001, 0.05, 0.1)
    weak = RankTest(0, 0.4, 0.05, 0.55)
    safe = {"GA": True, "FA": True}
    assert decide({"GA": 95, "FA": 80}, strong_ga, safe)[0] == "GA"
    assert decide({"GA": 80, "FA": 95}, strong_fa, safe)[0] == "FA"
    assert decide({"GA": 95, "FA": 80}, weak, safe)[0] is None  # not significant
    assert decide({"GA": 95, "FA": 94.8}, strong_ga, safe)[0] is None  # scores too close
    assert decide({"GA": 95, "FA": 80}, strong_fa, safe)[0] is None  # evidence disagrees
    assert decide({"GA": 99, "FA": 50}, strong_ga, {"GA": False, "FA": True})[0] == "FA"  # unsafe cannot win


def test_scores():
    assert normalized_scores(50, 100, 0) == (100, 50)
    assert normalized_scores(0, 0, 0) == (100, 100) and normalized_scores(0, 1, 1) == (100, 50)
    assert metric_winner(100, 100.5) == "Tie" and metric_winner(90, 100) == "GA"


def test_experiment_verdict_and_texts(experiment):
    runs = experiment.runs
    assert len(runs) == 8 and runs["safe"].all() and (runs["conflicts"] == 0).all()
    assert (runs["evaluations"] == experiment.config.budget).all()
    assert runs["seed"].is_unique
    verdict = judge(experiment)
    assert min(verdict.best_costs.values()) == pytest.approx(runs["cost"].min())
    assert is_safe(verdict.best_timetable)
    assert len(explanation(experiment, verdict)) == 7 and len(conclusion(experiment, verdict)) == 6
    frame = timetable_frame(verdict.best_timetable, verdict.initial_timetable)
    assert frame["Delay (min)"].sum() == verdict.best_metrics[verdict.best_source].delay


def test_reported_numbers_are_reproducible(experiment):
    again = run_experiment(experiment.config)
    columns = ["algorithm", "run", "cost", "delay", "waiting", "completion"]
    assert again.runs[columns].equals(experiment.runs[columns])


def test_history_database(experiment, tmp_path):
    path = tmp_path / "history.db"
    assert load(experiment.config, path) is None
    save(experiment, path)
    loaded = load(experiment.config, path)
    assert loaded.solutions == experiment.solutions and loaded.histories == experiment.histories
    assert np.allclose(loaded.runs["cost"], experiment.runs["cost"])
    assert judge(loaded).scores == pytest.approx(judge(experiment).scores)
    assert load(Config("Other", NORMAL), path) is None and len(history_table(path)) == 1


def test_live_simulation_matches_a_direct_run():
    config = Config("Test", NORMAL, population=12, iterations=10)
    live = LiveSimulation(config, ("GA", "FA"), seed=4)
    while not live.finished:
        live.advance(3)
    direct = GeneticAlgorithm(NORMAL, 12, 10, 4).run()
    assert live.optimizers["GA"].history == direct.history and live.progress == 1


def test_charts_and_animation(experiment):
    verdict = judge(experiment)
    charts = [comparison_charts.convergence(experiment.histories and {"GA": experiment.histories["GA"][0]}, "t", 10),
              comparison_charts.bars({"Initial": 5, "GA": 0, "FA": 2}, "t", "y"),
              comparison_charts.average_performance(experiment.runs), comparison_charts.run_spread(experiment.runs),
              comparison_charts.score_chart(verdict), railway_map.geographic_map(),
              railway_map.time_distance(verdict.best_timetable, "t", conflicts=True)]
    assert all(c.data and c.to_json() for c in charts)
    trains = (Train(1, "</script><b>x", "Express", 0, 5, 480, 64, 2), *NORMAL.trains)
    html = animation_html(Evaluator(Problem(trains, 2)).timetable(), "label")
    assert "</script><b>x" not in html and "__DATA__" not in html


def test_pdfs(experiment):
    verdict = judge(experiment)
    details = {"name": "A & B <Test>", "usn": "1XX00XX000"}
    for pdf in (comparison_pdf(experiment, verdict), academic_pdf(experiment, verdict, details),
                academic_pdf(experiment, verdict, details, [(experiment, verdict)] * 3)):
        assert pdf.startswith(b"%PDF") and len(pdf) > 50_000
