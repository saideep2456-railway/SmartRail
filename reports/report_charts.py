"""Print-friendly charts for the PDF (Matplotlib, no browser needed)."""
from io import BytesIO

from matplotlib.figure import Figure

from railway.stations import STATIONS
from railway.train_data import to_clock
from simulation.experiment_runner import mean_history

# Slightly darker than on screen so that they print well on white paper.
COLOURS = {"Initial": "#7a879b", "GA": "#1f66c1", "FA": "#00866c"}
WAIT = "#e0a100"
LABELS = {"Initial": "Initial", "GA": "Genetic Algorithm", "FA": "Firefly Algorithm"}


def _figure(width: float, height: float):
    figure = Figure(figsize=(width, height), layout="constrained")
    axes = figure.subplots()
    axes.spines[["top", "right"]].set_visible(False)
    axes.grid(axis="y", color="#dde3ec", linewidth=0.8)
    axes.set_axisbelow(True)
    return figure, axes


def _png(figure) -> BytesIO:
    buffer = BytesIO()
    figure.savefig(buffer, format="png", dpi=170)
    buffer.seek(0)
    return buffer


def convergence_chart(experiment) -> BytesIO:
    figure, axes = _figure(6.6, 3.2)
    for key, line in (("GA", "-"), ("FA", "--")):
        axes.plot(mean_history(experiment, key), line, color=COLOURS[key], linewidth=2, label=LABELS[key])
    axes.set(title=f"Average convergence over {experiment.config.runs} runs", xlabel="Iteration",
             ylabel="Best scheduling cost")
    axes.legend(frameon=False)
    return _png(figure)


def bar_chart(values: dict[str, float], title: str, axis: str, digits: int = 0) -> BytesIO:
    figure, axes = _figure(3.4, 2.7)
    bars = axes.bar([LABELS[k].replace(" ", "\n") for k in values], list(values.values()),
                    color=[COLOURS[k] for k in values], width=0.55)
    axes.bar_label(bars, fmt=f"%.{digits}f", padding=2, fontsize=9)
    axes.set_title(title, fontsize=10.5)
    axes.set_ylabel(axis, fontsize=9)
    axes.tick_params(labelsize=8.5)
    axes.margins(y=0.15)
    return _png(figure)


def spread_chart(experiment) -> BytesIO:
    figure, axes = _figure(6.6, 2.4)
    runs = experiment.runs
    for y, key in ((1, "GA"), (0, "FA")):
        costs = runs.loc[runs["algorithm"] == key, "cost"]
        offsets = [y - 0.2 + 0.4 * i / max(1, len(costs) - 1) for i in range(len(costs))]
        axes.scatter(costs, offsets, color=COLOURS[key], s=24, alpha=0.8)
        axes.plot([costs.median()] * 2, [y - 0.32, y + 0.32], color="#1a2433", linewidth=2)
    axes.set_yticks([0, 1], ["FA", "GA"])
    axes.set(title="Final cost of every run (black line = median)", xlabel="Final scheduling cost", ylim=(-0.5, 1.5))
    return _png(figure)


def score_bars(verdict) -> BytesIO:
    scored = [m for m in verdict.metrics if m.weight]
    names = ["Overall score"] + [m.label for m in scored]
    figure, axes = _figure(6.6, 3.4)
    for offset, key in ((-0.19, "GA"), (0.19, "FA")):
        values = [verdict.scores[key]] + [m.ga_score if key == "GA" else m.fa_score for m in scored]
        bars = axes.barh([i + offset for i in range(len(names))], values, height=0.35, color=COLOURS[key],
                         label=LABELS[key])
        axes.bar_label(bars, fmt="%.1f", padding=2, fontsize=8)
    axes.set_yticks(range(len(names)), names)
    axes.invert_yaxis()
    axes.grid(axis="y", visible=False)
    axes.set(title="Performance score", xlabel="Points (100 = better algorithm on that metric)", xlim=(0, 110))
    axes.legend(frameon=False, loc="upper center", bbox_to_anchor=(0.5, -0.2), ncols=2)
    return _png(figure)


def time_distance_chart(timetable, title: str) -> BytesIO:
    figure, axes = _figure(6.6, 3.3)
    for j in timetable.journeys:
        x = [t for m in j.movements for t in (m.enter, m.exit)]
        y = [STATIONS[s].km for m in j.movements for s in (m.from_station, m.to_station)]
        axes.plot(x, y, color=COLOURS["GA" if j.train.northbound else "FA"], linewidth=1.5)
        for m in j.movements:
            if m.wait:
                axes.plot([m.ready, m.enter], [STATIONS[m.from_station].km] * 2, color=WAIT, linewidth=4)
        axes.annotate(str(j.train.number), (x[0], y[0]), textcoords="offset points",
                      xytext=(0, -10 if j.train.northbound else 4), fontsize=7.5, ha="center")
    axes.set_yticks([s.km for s in STATIONS], [s.name for s in STATIONS])
    axes.set_ylim(-5, STATIONS[-1].km + 5)
    low, high = min(j.departure for j in timetable.journeys), max(j.arrival for j in timetable.journeys)
    ticks = list(range(low // 30 * 30, high + 30, 30))
    axes.set_xticks(ticks, [to_clock(t) for t in ticks], rotation=45 if len(ticks) > 10 else 0)
    axes.set_xlabel("Time of day (blue = northbound, green = southbound, yellow = waiting)")
    axes.set_title(title)
    return _png(figure)
