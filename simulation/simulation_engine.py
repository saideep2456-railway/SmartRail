"""Live optimization: advances one or both algorithms a little at a time."""
from algorithms.firefly_algorithm import FireflyAlgorithm
from algorithms.genetic_algorithm import GeneticAlgorithm

from .experiment_runner import Config


class LiveSimulation:
    def __init__(self, config: Config, algorithms: tuple[str, ...], seed: int):
        self.config = config
        self.seed = seed
        self.optimizers = {}
        if "GA" in algorithms:
            self.optimizers["GA"] = GeneticAlgorithm(
                config.problem, config.population, config.iterations, seed, config.ga)
        if "FA" in algorithms:
            self.optimizers["FA"] = FireflyAlgorithm(
                config.problem, config.population, config.iterations, seed, config.fa)

    def advance(self, iterations: int = 1) -> None:
        for optimizer in self.optimizers.values():
            for _ in range(iterations):
                optimizer.step()

    @property
    def iteration(self) -> int:
        return max(o.iteration for o in self.optimizers.values())

    @property
    def finished(self) -> bool:
        return all(o.finished for o in self.optimizers.values())

    @property
    def progress(self) -> float:
        return self.iteration / self.config.iterations

    def best_timetable(self, key: str):
        optimizer = self.optimizers[key]
        return optimizer.evaluator.timetable(optimizer.best)
