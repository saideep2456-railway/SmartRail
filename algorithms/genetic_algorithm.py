"""Genetic Algorithm (GA), written from scratch.

Chromosome = whole-minute departure changes, one gene per train.
"""
from dataclasses import dataclass

import numpy as np

from .base import Optimizer
from .problem import Problem


@dataclass(frozen=True)
class GASettings:
    crossover: float = 0.7  # chance that two parents are mixed
    mutation: float = 0.15  # chance that each gene is changed
    elitism: int = 2  # best schedules copied unchanged
    tournament: int = 3  # schedules competing in each selection
    small_change: int = 6  # size of a small timetable change (minutes)


class GeneticAlgorithm(Optimizer):
    key = "GA"
    name = "Genetic Algorithm"

    def __init__(self, problem: Problem, population_size=30, iterations=80, seed=1,
                 settings: GASettings = GASettings()):
        self.settings = settings
        super().__init__(problem, population_size, iterations, seed)

    def select(self) -> np.ndarray:
        """Tournament selection: pick a few schedules at random and keep the best one."""
        rivals = self.rng.integers(0, self.population_size, self.settings.tournament)
        return self.population[rivals[np.argmin(self.costs[rivals])]]

    def crossover(self, mother: np.ndarray, father: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """Uniform crossover: each train's departure comes from one parent or the other."""
        if self.rng.random() >= self.settings.crossover:
            return mother.copy(), father.copy()
        swap = self.rng.random(len(mother)) < 0.5
        return np.where(swap, father, mother), np.where(swap, mother, father)

    def mutate(self, child: np.ndarray) -> np.ndarray:
        """Change a few departures: usually by a little, sometimes to any allowed value."""
        p, s = self.problem, self.settings
        chosen = self.rng.random(len(child)) < s.mutation
        little = child + self.rng.integers(-s.small_change, s.small_change + 1, len(child))
        anywhere = self.rng.integers(p.earliest, p.latest + 1, len(child))
        changed = np.where(self.rng.random(len(child)) < 0.8, little, anywhere)
        return np.clip(np.where(chosen, changed, child), p.earliest, p.latest)

    def _advance(self) -> None:
        children = []
        while len(children) < self.population_size:
            for child in self.crossover(self.select(), self.select()):
                children.append(self.mutate(child))
        children = np.array(children[: self.population_size])
        costs = self._evaluate(children)
        # Elitism: the best old schedules replace the worst children.
        keep = self.settings.elitism
        if keep:
            elite = np.argsort(self.costs, kind="stable")[:keep]
            worst = np.argsort(costs, kind="stable")[-keep:]
            children[worst], costs[worst] = self.population[elite], self.costs[elite]
        self.population, self.costs = children, costs