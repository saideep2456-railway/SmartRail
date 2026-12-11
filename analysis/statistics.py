"""Statistics for the independent runs."""
from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy.stats import mannwhitneyu

ALPHA = 0.05
SUCCESS_MARGIN = 0.05  # a run succeeds if it is within 5% of the best cost found by anyone


def describe(values) -> dict[str, float]:
    v = np.asarray(values, dtype=float)
    spread = len(v) > 1
    return {"Mean": float(v.mean()), "Median": float(np.median(v)),
            "Minimum": float(v.min()), "Maximum": float(v.max()),
            "Standard deviation": float(v.std(ddof=1)) if spread else 0.0,
            "Variance": float(v.var(ddof=1)) if spread else 0.0}


def success_rate(costs, best_known: float) -> float:
    """Percentage of runs that end within 5% of the best known cost."""
    return float(np.mean(np.asarray(costs) <= best_known * (1 + SUCCESS_MARGIN) + 1e-9) * 100)


def summary_table(runs: pd.DataFrame, column: str = "cost") -> pd.DataFrame:
    split = {name: runs.loc[runs["algorithm"] == name, column] for name in ("GA", "FA")}
    table = {name: describe(values) for name, values in split.items()}
    if column == "cost":
        best = runs["cost"].min()
        for name, values in split.items():
            table[name]["Success rate (%)"] = success_rate(values, best)
    return pd.DataFrame(table)


@dataclass(frozen=True)
class RankTest:
    statistic: float
    p_value: float
    alpha: float
    ga_better_chance: float  # chance that a random GA run beats a random FA run (ties count half)

    @property
    def significant(self) -> bool:
        return self.p_value < self.alpha


def mann_whitney(ga, fa, alpha: float = ALPHA) -> RankTest:
    """Two-sided Mann-Whitney U test. Lower values are better."""
    ga, fa = np.asarray(ga, dtype=float), np.asarray(fa, dtype=float)
    pairs = len(ga) * len(fa)
    if np.ptp(np.concatenate([ga, fa])) == 0:  # all results identical: nothing to test
        return RankTest(pairs / 2, 1.0, alpha, 0.5)
    statistic, p_value = mannwhitneyu(ga, fa, alternative="two-sided")
    return RankTest(float(statistic), float(p_value), alpha, 1 - float(statistic) / pairs)


def format_p(p: float) -> str:
    """'p < 0.001' or 'p = 0.034'."""
    return "p < 0.001" if p < 0.001 else f"p = {p:.3f}"


def interpret(result: RankTest, runs: int) -> str:
    p = format_p(result.p_value)
    if result.significant:
        better = "Genetic Algorithm" if result.ga_better_chance > 0.5 else "Firefly Algorithm"
        return (f"The difference is statistically significant ({p}, below {result.alpha}). Over {runs} runs "
                f"each, the {better} reached lower costs more often than chance alone would explain.")
    return (f"The difference is NOT statistically significant ({p}, not below {result.alpha}). "
            f"With {runs} runs each, the gap between the algorithms could be down to chance.")
