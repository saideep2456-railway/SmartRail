"""Firefly Algorithm (FA) with an integer adaptation, written from scratch.

The standard algorithm (Yang, 2009) moves fireflies through continuous space:

    x_i  <-  x_i + beta0 * exp(-gamma * r^2) * (x_j - x_i) + alpha * random step

Departure changes are whole minutes, so two things are adapted:

* Distance r is the root-mean-square difference between two schedules divided by
  the allowed range. It is always between 0 and 1, whatever the number of trains,
  so `gamma` keeps the same meaning in every scenario.
* The new position is rounded at random: 4.3 becomes 4 with 70% chance and 5 with
  30% chance. The average stays 4.3, so the rounded move is unbiased and even a
  weak attraction still has an effect. Ordinary rounding would cancel small moves.

There is no selection, crossover, or generation replacement here: each firefly
keeps its identity and travels towards brighter (better) fireflies.
"""
from dataclasses import dataclass

import numpy as np

from .base import Optimizer
from .problem import Problem


@dataclass(frozen=True)
class FASettings:
    alpha: float = 0.25  # size of the random step, as a share of the allowed range
    beta: float = 0.4  # attraction at zero distance
    gamma: float = 5.0  # how fast attraction fades with distance
    cooling: float = 0.96  # the random step shrinks by this factor every iteration


class FireflyAlgorithm(Optimizer):
    key = "FA"
    name = "Firefly Algorithm"

    def __init__(self, problem: Problem, population_size=30, iterations=80, seed=1,
                 settings: FASettings = FASettings()):
        self.settings = settings
        self.range = problem.latest - problem.earliest
        super().__init__(problem, population_size, iterations, seed)

    @staticmethod
    def brightness(costs: np.ndarray) -> np.ndarray:
        """A cheaper timetable shines brighter."""
        return 1.0 / (1.0 + costs)

    def distance(self, a: np.ndarray, b: np.ndarray) -> float:
        """0 = identical schedules, 1 = as different as the limits allow."""
        return float(np.sqrt(np.mean((a - b) ** 2)) / self.range)

    def attractiveness(self, distance: float) -> float:
        return self.settings.beta * float(np.exp(-self.settings.gamma * distance ** 2))

    def to_schedule(self, position: np.ndarray) -> np.ndarray:
        """Unbiased random rounding to whole minutes, then back inside the limits."""
        rounded = np.floor(position + self.rng.random(position.shape)).astype(int)
        return np.clip(rounded, self.problem.earliest, self.problem.latest)

    def _advance(self) -> None:
        light = self.brightness(self.costs)
        step = self.settings.alpha * self.settings.cooling ** self.iteration * self.range
        moved = np.empty_like(self.population)
        for i in range(self.population_size):
            position = self.population[i].astype(float)
            # Visit every brighter firefly, dimmest first, so the brightest has the last word.
            brighter = np.flatnonzero(light > light[i])
            for j in brighter[np.argsort(light[brighter], kind="stable")]:
                pull = self.attractiveness(self.distance(position, self.population[j]))
                position += pull * (self.population[j] - position)
            position += step * self.rng.normal(0.0, 1.0, position.shape)
            moved[i] = self.to_schedule(position)
        costs = self._evaluate(moved)
        # The brightest firefly has nobody to follow; it only accepts an improving random step.
        leader = int(np.argmax(light))
        if costs[leader] > self.costs[leader]:
            moved[leader], costs[leader] = self.population[leader], self.costs[leader]
        self.population, self.costs = moved, costs