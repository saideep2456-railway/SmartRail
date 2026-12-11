"""Simple Plotly charts. Every value comes from a completed simulation."""
import numpy as np
import plotly.graph_objects as go

from . import theme


def style(figure: go.Figure, title: str, height: int = 380) -> go.Figure:
    figure.update_layout(
        title={"text": title, "font": {"size": 18, "color": theme.TEXT}, "x": 0.01, "xanchor": "left"},
        height=height, paper_bgcolor=theme.CARD, plot_bgcolor=theme.CARD,
        font={"color": theme.TEXT, "size": 14}, margin={"l": 20, "r": 24, "t": 56, "b": 92},
        legend={"orientation": "h", "yref": "container", "y": 0.02, "yanchor": "bottom", "x": 0.0, "title": None},
        hoverlabel={"bgcolor": "#1b3154", "font": {"color": theme.TEXT, "size": 14}}, uirevision="keep")
    grid = {"gridcolor": "rgba(157,176,204,.16)", "zeroline": False, "automargin": True,
            "title_font": {"color": theme.MUTED}, "tickfont": {"color": theme.MUTED}}
    figure.update_xaxes(**grid)
    figure.update_yaxes(**grid)
    return figure


def convergence(histories: dict[str, list[float]], title: str, iterations: int) -> go.Figure:
    """Best cost found so far, per iteration. `histories` maps 'GA' / 'FA' to a list."""
    figure = go.Figure()
    for key, history in histories.items():
        figure.add_trace(go.Scatter(
            x=list(range(len(history))), y=[float(h) for h in history], mode="lines", name=theme.FULL_NAMES[key],
            line={"color": theme.SERIES[key], "width": 3, "dash": "solid" if key == "GA" else "dash"},
            hovertemplate="Iteration %{x}: cost %{y:.1f}<extra>" + key + "</extra>"))
    style(figure, title, 380)
    figure.update_layout(hovermode="x unified", showlegend=True)
    figure.update_xaxes(title="Iteration", range=[0, iterations])
    figure.update_yaxes(title="Scheduling cost (lower is better)")
    return figure


def bars(values: dict[str, float], title: str, axis: str, digits: int = 0) -> go.Figure:
    """One bar per timetable / algorithm. Keys: 'Initial', 'GA', 'FA'."""
    figure = go.Figure()
    for key, value in values.items():
        figure.add_trace(go.Bar(
            x=[theme.FULL_NAMES[key].replace(" ", "<br>", 1)], y=[value], name=theme.FULL_NAMES[key],
            marker={"color": theme.SERIES[key], "cornerradius": 4}, width=0.5,
            text=[f"{value:,.{digits}f}"], textposition="outside", textfont={"size": 17, "color": theme.TEXT},
            hovertemplate=f"{theme.FULL_NAMES[key]}: %{{y:,.{digits}f}}<extra></extra>", cliponaxis=False))
    style(figure, title)
    figure.update_layout(showlegend=True)
    figure.update_yaxes(title=axis, rangemode="tozero", range=[0, max(max(values.values()) * 1.15, 1e-9)])
    return figure


def average_performance(runs) -> go.Figure:
    """Mean of all independent runs, with the standard deviation as a whisker."""
    labels = {"delay": "Total delay", "waiting": "Waiting time", "completion": "Completion time"}
    figure = go.Figure()
    for key in ("GA", "FA"):
        rows = runs[runs["algorithm"] == key]
        means = [rows[c].mean() for c in labels]
        spread = [rows[c].std(ddof=1) if len(rows) > 1 else 0 for c in labels]
        figure.add_trace(go.Bar(
            x=list(labels.values()), y=means, name=theme.FULL_NAMES[key],
            marker={"color": theme.SERIES[key], "cornerradius": 4},
            error_y={"type": "data", "array": spread, "color": theme.TEXT, "thickness": 1.5, "width": 5},
            text=[f"{m:.0f}" for m in means], textposition="inside", insidetextanchor="start",
            textfont={"color": "#ffffff", "size": 15}, customdata=spread,
            hovertemplate="%{x}: %{y:.1f} ± %{customdata:.1f} min<extra>" + key + "</extra>"))
    style(figure, f"Average performance over {len(runs) // 2} independent runs")
    figure.update_layout(barmode="group", bargap=0.35, bargroupgap=0.08)
    figure.update_yaxes(title="Minutes", rangemode="tozero")
    return figure


def run_spread(runs) -> go.Figure:
    """Every run as one dot: tight clusters mean consistent results."""
    figure = go.Figure()
    for position, key in enumerate(("FA", "GA")):
        costs = runs.loc[runs["algorithm"] == key, "cost"].to_numpy()
        jitter = np.linspace(-0.2, 0.2, len(costs))
        figure.add_trace(go.Scatter(
            x=costs, y=position + jitter, mode="markers", name=theme.FULL_NAMES[key],
            marker={"color": theme.SERIES[key], "size": 10, "line": {"color": theme.CARD, "width": 1.5}},
            hovertemplate="Final cost %{x:.1f}<extra>" + key + "</extra>"))
        figure.add_trace(go.Scatter(
            x=[np.median(costs)] * 2, y=[position - 0.32, position + 0.32], mode="lines", showlegend=False,
            line={"color": theme.TEXT, "width": 3},
            hovertemplate="Median %{x:.1f}<extra>" + key + "</extra>"))
    style(figure, "Final cost of every run (white line = median)")
    figure.update_layout(legend_traceorder="reversed")
    figure.update_xaxes(title="Final scheduling cost (lower is better)")
    figure.update_yaxes(tickvals=[0, 1], ticktext=["FA", "GA"], range=[-0.6, 1.6], title=None, showgrid=False)
    return figure


def score_chart(verdict) -> go.Figure:
    """Points out of 100 for each scored metric, plus the weighted total."""
    scored = [m for m in verdict.metrics if m.weight]
    names = ["OVERALL SCORE"] + [f"{m.label} ({m.weight:.0%})" for m in scored]
    points = {"GA": [verdict.scores["GA"]] + [m.ga_score for m in scored],
              "FA": [verdict.scores["FA"]] + [m.fa_score for m in scored]}
    figure = go.Figure()
    for key in ("FA", "GA"):  # reversed so that GA is drawn on top in a horizontal chart
        figure.add_trace(go.Bar(
            y=names[::-1], x=points[key][::-1], orientation="h", name=theme.FULL_NAMES[key],
            marker={"color": theme.SERIES[key], "cornerradius": 4},
            text=[f"{v:.1f}" for v in points[key][::-1]], textposition="outside",
            textfont={"color": theme.TEXT}, cliponaxis=False,
            hovertemplate="%{y}: %{x:.1f} points<extra>" + key + "</extra>"))
    style(figure, "Performance score (100 = the better algorithm on that metric)", 470)
    figure.update_layout(barmode="group", bargap=0.3, bargroupgap=0.08, legend_traceorder="reversed")
    figure.update_xaxes(title="Points", range=[0, 112])
    return figure
