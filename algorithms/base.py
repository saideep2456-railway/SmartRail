"""Book-keeping shared by both algorithms. It contains NO search logic."""
from abc import ABC, abstractmethod
from time import perf_counter

import numpy as np

from .problem import Evaluator, Problem


class Optimizer(ABC):
    """Runs one iteration per `step()` so that the screen can update in between.

    Fair comparison: each iteration costs exactly `population_size` evaluations in
    both algorithms, so equal settings give an equal evaluation budget.
    """
    key = ""
    name = ""

    def __init__(self, problem: Problem, population_size: int, iterations: int, seed: int):
        self.evaluator = Evaluator(problem)
        self.problem = problem
        self.population_size = population_size
        self.iterations = iterations
        self.rng = np.random.default_rng(seed)
        self.seed = seed
        self.iteration = 0
        self.evaluations = 0
        started = perf_counter()
        self.population = self.evaluator.random_population(self.rng, population_size)
        self.costs = self._evaluate(self.population)
        best = int(np.argmin(self.costs))
        self.best = self.population[best].copy()
        self.best_cost = float(self.costs[best])
        self.history = [self.best_cost]
        self.seconds = perf_counter() - started

    def _evaluate(self, candidates: np.ndarray) -> np.ndarray:
        self.evaluations += len(candidates)
        return np.array([self.evaluator.cost(c) for c in candidates.tolist()])

    @property
    def finished(self) -> bool:
        return self.iteration >= self.iterations

    def step(self) -> None:
        """One generation / iteration, followed by best-solution tracking."""
        if self.finished:
            return
        started = perf_counter()
        self._advance()
        best = int(np.argmin(self.costs))
        if self.costs[best] < self.best_cost:
            self.best_cost = float(self.costs[best])
            self.best = self.population[best].copy()
        self.iteration += 1
        self.history.append(self.best_cost)
        self.seconds += perf_counter() - started

    def run(self) -> "Optimizer":
        while not self.finished:
            self.step()
        return self

    @property
    def converged_at(self) -> int:
        """First iteration that reached 99% of the total improvement."""
        target = self.history[-1] + 0.01 * (self.history[0] - self.history[-1])
        return next(i for i, cost in enumerate(self.history) if cost <= target + 1e-9)

    @abstractmethod
    def _advance(self) -> None:
        """Replace `population` and `costs` with the next iteration."""