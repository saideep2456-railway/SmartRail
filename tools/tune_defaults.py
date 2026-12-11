"""How the default settings were chosen: an equal-sized grid (12 settings) for each algorithm.

Uses seeds 50000+, which the reported experiments never use.
Run from the project folder:  python tools/tune_defaults.py
"""
import sys
from itertools import product
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from algorithms.firefly_algorithm import FASettings, FireflyAlgorithm  # noqa: E402
from algorithms.genetic_algorithm import GASettings, GeneticAlgorithm  # noqa: E402
from algorithms.problem import Problem  # noqa: E402
from railway.train_data import SCENARIOS  # noqa: E402

GRID = {
    GeneticAlgorithm: [GASettings(crossover=c, mutation=m, elitism=e)
                       for c, m, e in product((0.7, 0.9), (0.08, 0.15, 0.25), (1, 2))],
    FireflyAlgorithm: [FASettings(alpha=a, beta=b, gamma=g)
                       for a, b, g in product((0.08, 0.15, 0.25), (0.4, 0.8), (1.0, 5.0))],
}

if __name__ == "__main__":
    for algorithm, options in GRID.items():
        print(algorithm.name)
        rows = []
        for option in options:
            means = [np.mean([algorithm(Problem(s.trains, s.gap), seed=50000 + i, settings=option).run().best_cost
                              for i in range(10)]) for s in SCENARIOS.values()]
            rows.append((sum(means), means, option))
        for total, means, option in sorted(rows, key=lambda r: r[0]):
            print(f"  {total:8.1f}  {np.round(means, 1)}  {option}")