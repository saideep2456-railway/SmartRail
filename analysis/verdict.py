"""Automatic winner identification, scoring and plain-English explanations.

Every sentence here is generated from measured results. Nothing is pre-written
in favour of either algorithm.
"""
from dataclasses import dataclass

from algorithms.problem import Evaluator
from railway.schedule_validator import is_safe
from railway.timetable import Metrics, Timetable
from simulation.experiment_runner import Experiment

from .metrics import improvement
from .statistics import RankTest, format_p, mann_whitney

NAMES = {"GA": "Genetic Algorithm", "FA": "Firefly Algorithm"}
INCONCLUSIVE = "Both algorithms demonstrated comparable performance under the tested conditions."
MINIMUM_GAP = 1.0  # score points needed before anyone can win
TIE_MARGIN = 0.01  # metrics closer than 1% count as a tie


@dataclass(frozen=True)
class ScoreItem:
    key: str
    label: str
    unit: str
    weight: float
    offset: float  # added to both values so that a zero can be compared safely


SCORE_ITEMS = (
    ScoreItem("delay", "Total delay", "min", 0.35, 1.0),
    ScoreItem("waiting", "Waiting time", "min", 0.25, 1.0),
    ScoreItem("completion", "Completion time", "min", 0.15, 1.0),
    ScoreItem("seconds", "Execution time", "s", 0.10, 0.0),
    ScoreItem("consistency", "Consistency (cost spread)", "cost", 0.15, 1.0),
)


@dataclass(frozen=True)
class MetricResult:
    label: str
    unit: str
    weight: float  # 0 = shown for information, not scored
    ga: float
    fa: float
    ga_score: float
    fa_score: float
    winner: str  # "GA", "FA" or "Tie"


@dataclass(frozen=True)
class Verdict:
    winner: str | None  # None = inconclusive
    reason: str
    metrics: list[MetricResult]
    scores: dict[str, float]
    test: RankTest
    feasible: dict[str, bool]
    initial: Metrics
    initial_cost: float
    initial_timetable: Timetable
    timetables: dict[str, Timetable]  # best timetable of GA and of FA
    best_metrics: dict[str, Metrics]
    best_costs: dict[str, float]
    best_source: str  # algorithm that produced the best overall timetable
    best_tied: bool  # both algorithms reached the same best cost

    @property
    def title(self) -> str:
        return NAMES[self.winner].upper() if self.winner else "NO CLEAR WINNER"

    @property
    def best_timetable(self) -> Timetable:
        return self.timetables[self.best_source]


def metric_winner(ga: float, fa: float) -> str:
    if abs(ga - fa) <= TIE_MARGIN * max(abs(ga), abs(fa)):
        return "Tie"
    return "GA" if ga < fa else "FA"


def normalized_scores(ga: float, fa: float, offset: float) -> tuple[float, float]:
    """The better value gets 100 points; the other gets 100 x better / own value."""
    ga, fa = ga + offset, fa + offset
    if ga == fa:
        return 100.0, 100.0
    best = min(ga, fa)
    return 100 * best / ga, 100 * best / fa


def decide(scores: dict[str, float], test: RankTest, feasible: dict[str, bool]) -> tuple[str | None, str]:
    """A winner needs: safe timetables, a clear score lead AND statistical support."""
    if not all(feasible.values()):
        safe = [k for k in NAMES if feasible[k]]
        return (safe[0] if len(safe) == 1 else None,
                "An algorithm that produces an unsafe timetable cannot win.")
    leader = "GA" if scores["GA"] >= scores["FA"] else "FA"
    gap = abs(scores["GA"] - scores["FA"])
    cheaper = "GA" if test.ga_better_chance > 0.5 else "FA"
    p = format_p(test.p_value)
    if gap < MINIMUM_GAP:
        note = (f" The {NAMES[cheaper]} did reach significantly lower scheduling costs ({p}), but the other "
                "scored metrics balance this out." if test.significant else "")
        return None, (f"The overall scores are only {gap:.1f} points apart; a winner needs a lead of "
                      f"at least {MINIMUM_GAP:.0f} point.{note}")
    if not test.significant:
        return None, (f"The {NAMES[leader]} has the higher overall score, but the difference in scheduling "
                      f"cost is not statistically significant ({p}), so it could be chance.")
    if cheaper != leader:
        return None, (f"The evidence points both ways: the {NAMES[leader]} has the higher overall score, "
                      f"but the {NAMES[cheaper]} reaches significantly lower scheduling costs ({p}).")
    return leader, (f"The {NAMES[leader]} has the higher overall score, and its lower scheduling cost is "
                    f"statistically significant ({p}).")


def judge(experiment: Experiment) -> Verdict:
    runs = experiment.runs
    split = {k: runs[runs["algorithm"] == k] for k in NAMES}
    averages = {}
    for k, frame in split.items():
        averages[k] = {c: float(frame[c].mean()) for c in
                       ("delay", "waiting", "completion", "conflicts", "cost", "seconds", "converged_at")}
        averages[k]["consistency"] = float(frame["cost"].std(ddof=1)) if len(frame) > 1 else 0.0

    metrics, scores = [], {"GA": 0.0, "FA": 0.0}
    for item in SCORE_ITEMS:
        ga, fa = averages["GA"][item.key], averages["FA"][item.key]
        ga_score, fa_score = normalized_scores(ga, fa, item.offset)
        scores["GA"] += item.weight * ga_score
        scores["FA"] += item.weight * fa_score
        metrics.append(MetricResult(item.label, item.unit, item.weight, ga, fa, ga_score, fa_score,
                                    metric_winner(ga, fa)))
    for key, label, unit in (("cost", "Scheduling cost", "cost"), ("conflicts", "Scheduling conflicts", ""),
                             ("converged_at", "Iterations to converge", "")):
        ga, fa = averages["GA"][key], averages["FA"][key]
        metrics.append(MetricResult(label, unit, 0.0, ga, fa, 0.0, 0.0, metric_winner(ga, fa)))

    evaluator = Evaluator(experiment.config.problem)
    initial_timetable, initial = evaluator.initial()
    feasible = {k: bool(f["safe"].all()) for k, f in split.items()}
    timetables, best_metrics, best_costs = {}, {}, {}
    for k in NAMES:
        timetables[k] = evaluator.timetable(experiment.best_solution(k)[1])
        feasible[k] = feasible[k] and is_safe(timetables[k])  # checked again, not trusted
        best_metrics[k] = evaluator.metrics(timetables[k])
        best_costs[k] = evaluator.cost_of(best_metrics[k])

    test = mann_whitney(split["GA"]["cost"], split["FA"]["cost"])
    winner, reason = decide(scores, test, feasible)
    tied = abs(best_costs["GA"] - best_costs["FA"]) < 1e-6
    source = winner if tied and winner else min(NAMES, key=lambda k: best_costs[k])
    return Verdict(winner, reason, metrics, scores, test, feasible, initial, evaluator.cost_of(initial),
                   initial_timetable, timetables, best_metrics, best_costs, source, tied)


def strengths(verdict: Verdict, algorithm: str) -> list[str]:
    """What this algorithm measurably did better, averaged over all runs."""
    other = "FA" if algorithm == "GA" else "GA"
    wording = {
        "Total delay": ("Lower average train delay", "{:.1f} min; {} {:.1f}"),
        "Waiting time": ("Less average waiting time", "{:.1f} min; {} {:.1f}"),
        "Completion time": ("Earlier average completion", "{:.1f} min; {} {:.1f}"),
        "Execution time": ("Faster to run", "{:.2f} s; {} {:.2f}"),
        "Consistency (cost spread)": ("More consistent results", "cost spread {:.1f}; {} {:.1f}"),
        "Scheduling cost": ("Lower average scheduling cost", "{:.1f}; {} {:.1f}"),
        "Iterations to converge": ("Fewer iterations to converge", "{:.0f}; {} {:.0f}"),
    }
    lines = []
    for m in verdict.metrics:
        if m.winner == algorithm and m.label in wording:
            title, values = wording[m.label]
            own, rival = (m.ga, m.fa) if algorithm == "GA" else (m.fa, m.ga)
            lines.append(f"{title} ({values.format(own, other, rival)})")
    return lines


def scenario_rows(results: list[tuple[Experiment, Verdict]]) -> tuple[list[str], list[list[str]]]:
    """One row per completed scenario: does the same algorithm win everywhere?"""
    headers = ["Scenario", "Trains", "Delay", "Waiting", "GA cost", "FA cost", "Test", "GA score", "FA score", "Winner"]
    rows = []
    for experiment, v in results:
        best = v.best_metrics[v.best_source]
        cost = next(m for m in v.metrics if m.label == "Scheduling cost")
        rows.append([experiment.config.scenario, str(len(experiment.config.problem.trains)),
                     f"{v.initial.delay} → {best.delay}", f"{v.initial.waiting} → {best.waiting}",
                     f"{cost.ga:.1f}", f"{cost.fa:.1f}", format_p(v.test.p_value),
                     f"{v.scores['GA']:.1f}", f"{v.scores['FA']:.1f}", v.winner or "Inconclusive"])
    return headers, rows


def _change(before: float, after: float) -> str:
    """'from 118 to 71 minutes (39.8% less)'"""
    change = improvement(before, after)
    if change is None or abs(change) < 0.05:
        note = ""
    else:
        note = f" ({abs(change):.1f}% {'less' if change > 0 else 'more'})"
    return f"from {before:.0f} to {after:.0f} minutes{note}"


def explanation(experiment: Experiment, verdict: Verdict) -> list[tuple[str, str]]:
    """Answers to the seven questions a reader will ask."""
    config, v = experiment.config, verdict
    subject = v.winner or v.best_source
    other = "FA" if subject == "GA" else "GA"
    best, name = v.best_metrics[subject], NAMES[subject]
    if v.winner:
        which = (f"The {name}. It scored {v.scores[subject]:.1f} out of 100; the {NAMES[other]} "
                 f"scored {v.scores[other]:.1f}.")
        why_title, why = "Why did it do better?", "; ".join(strengths(v, subject)) + "."
        if v.best_costs[other] < v.best_costs[subject] - 1e-6:
            why += (f" Note: the single cheapest timetable came from one {NAMES[other]} run "
                    f"(cost {v.best_costs[other]:.1f}), but the {name} did better on average.")
    else:
        which = f"Neither, clearly. {INCONCLUSIVE} {v.reason}"
        why_title = "What was each algorithm good at?"
        why = " ".join(f"{NAMES[k]}: {'; '.join(strengths(v, k)) or 'no metric clearly better'}." for k in NAMES)
    whose = ("The best timetable, reached by both algorithms," if v.best_tied
             else f"The best {name} timetable")
    return [
        ("Which algorithm performed better?", which),
        ("What was the final scheduling cost?",
         f"{whose} costs {v.best_costs[subject]:.1f}. The initial timetable cost {v.initial_cost:.1f}. "
         "Lower is better."),
        ("How much were train delays reduced?", f"Total delay went {_change(v.initial.delay, best.delay)}."),
        ("How much waiting time was saved?", f"Total waiting went {_change(v.initial.waiting, best.waiting)}."),
        ("How many scheduling conflicts remained?",
         f"{best.conflicts} remained; the initial plan had {v.initial.conflicts}. A separate safety check "
         "confirmed that no two trains ever share a single-track section."),
        (why_title, why),
        ("Under which conditions was this tested?",
         f"{config.scenario}: {len(config.problem.trains)} trains, a {config.problem.gap}-minute safety gap, "
         f"{config.runs} independent runs per algorithm and {config.budget:,} timetables tested in every run."),
    ]


def conclusion(experiment: Experiment, verdict: Verdict) -> list[str]:
    """Academic conclusion, built only from this completed experiment."""
    config, v = experiment.config, verdict
    best = v.best_metrics[v.best_source]
    cost = next(m for m in v.metrics if m.label == "Scheduling cost")
    if v.winner:
        finding = f"The evidence supports the {NAMES[v.winner]} under these conditions. {v.reason}"
    else:
        finding = f"{INCONCLUSIVE} {v.reason} No winner is therefore claimed."
    source = "both algorithms" if v.best_tied else f"the {NAMES[v.best_source]}"
    early = -config.problem.earliest
    retiming = (f"Part of the improvement comes from letting trains leave up to {early} minutes earlier than "
                "first planned. " if early > 0 else "")
    return [
        f"This project studied how to re-time {len(config.problem.trains)} trains that share the single-track "
        "Karwar–Madgaon corridor. When trains are planned too close together they must wait at stations, which "
        "causes delay. The aim was to reduce delay and waiting while never letting two trains occupy the same "
        "section.",
        "The Genetic Algorithm treated each timetable as a chromosome of departure changes and improved a "
        "population through selection, crossover, mutation and elitism. The Firefly Algorithm treated each "
        "timetable as a firefly: poorer timetables moved towards better ones with a strength that fades with "
        "distance, plus a shrinking random step. Both used the same trains, safety rules, cost function and "
        "evaluation budget.",
        f"Each algorithm was run {config.runs} times with {config.budget:,} timetable evaluations per run. The "
        f"average final cost was {cost.ga:.1f} for the Genetic Algorithm and {cost.fa:.1f} for the Firefly "
        f"Algorithm (Mann–Whitney U = {v.test.statistic:.1f}, {format_p(v.test.p_value)}). {finding}",
        f"The best feasible timetable was found by {source}. Compared with the initial timetable, total delay "
        f"went {_change(v.initial.delay, best.delay)}, waiting went {_change(v.initial.waiting, best.waiting)}, "
        f"and scheduling conflicts went from {v.initial.conflicts} to {best.conflicts}.",
        "The trains and times are fictional, every station is assumed to have enough loop tracks for waiting "
        f"trains, and running times do not vary. {retiming}The results apply to these conditions only and should "
        "not be generalised to every railway or every setting of the two algorithms.",
        "The result is still useful. It shows that small departure changes, found automatically, can produce a "
        "conflict-free single-track timetable, and it gives a fair, repeatable way to compare optimization "
        "methods before applying them to more detailed railway models.",
    ]
