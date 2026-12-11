"""The one shared problem that BOTH algorithms solve.

A candidate solution is a list of whole numbers, one per train: how many minutes
to move that train's departure (for example +6 means "leave 6 minutes later").
The dispatcher turns the list into a safe timetable and this file gives it a cost.
"""
from dataclasses import asdict, dataclass

import numpy as np

from railway.schedule_validator import find_conflicts
from railway.timetable import Dispatcher, Metrics, Timetable
from railway.train_data import Train


@dataclass(frozen=True)
class Weights:
    delay: float = 1.0
    waiting: float = 0.5
    conflict: float = 10.0
    completion: float = 0.2


@dataclass(frozen=True)
class Problem:
    """Fixed conditions of one experiment."""
    trains: tuple[Train, ...]
    gap: int
    weights: Weights = Weights()
    earliest: int = -10  # a train may leave at most 10 min earlier ...
    latest: int = 40  # ... or 40 min later than first planned

    def as_dict(self) -> dict:
        return asdict(self)


class Evaluator:
    """Scheduling cost = weighted delay + waiting + conflicts + completion (lower is better)."""

    def __init__(self, problem: Problem):
        self.problem = problem
        self.dispatcher = Dispatcher(problem.trains, problem.gap)
        self.size = len(problem.trains)

    def cost(self, shifts) -> float:
        # Dispatcher output never contains a conflict, so that term is always zero here.
        delay, waiting, completion = self.dispatcher.quick_metrics(shifts)
        w = self.problem.weights
        return w.delay * delay + w.waiting * waiting + w.completion * completion

    def cost_of(self, metrics: Metrics) -> float:
        w = self.problem.weights
        return (w.delay * metrics.delay + w.waiting * metrics.waiting
                + w.conflict * metrics.conflicts + w.completion * metrics.completion)

    def timetable(self, shifts=None) -> Timetable:
        return self.dispatcher.build(shifts)

    def metrics(self, timetable: Timetable) -> Metrics:
        return Metrics(timetable.delay, timetable.waiting,
                       len(find_conflicts(timetable)), timetable.completion)

    def initial(self) -> tuple[Timetable, Metrics]:
        """Initial timetable.

        Conflicts are counted in the printed plan. Delay, waiting and completion
        are what happens when that plan is operated safely without optimization.
        """
        operated = self.timetable()
        conflicts = len(find_conflicts(self.dispatcher.planned()))
        return operated, Metrics(operated.delay, operated.waiting, conflicts, operated.completion)

    def random_population(self, rng: np.random.Generator, size: int) -> np.ndarray:
        """Random candidates plus the unchanged original timetable."""
        p = self.problem
        population = rng.integers(p.earliest, p.latest + 1, (size, self.size))
        population[0] = 0
        return population