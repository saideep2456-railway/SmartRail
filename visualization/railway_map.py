"""Geographical map, time-distance diagram and the offline corridor strip."""
import plotly.graph_objects as go

from railway.schedule_validator import find_conflicts
from railway.stations import STATIONS
from railway.timetable import Timetable
from railway.train_data import to_clock

from . import theme
from .comparison_charts import style


def geographic_map() -> go.Figure:
    """Real station positions on a street map (map tiles need internet)."""
    lat, lon = [s.lat for s in STATIONS], [s.lon for s in STATIONS]
    figure = go.Figure()
    figure.add_trace(go.Scattermap(lat=lat, lon=lon, mode="lines", line={"width": 5, "color": theme.GA},
                                   hoverinfo="skip"))
    figure.add_trace(go.Scattermap(
        lat=lat, lon=lon, mode="markers+text", marker={"size": 15, "color": "#ffffff"},
        text=[s.name for s in STATIONS], textposition="middle right", textfont={"size": 15, "color": "#ffffff"},
        customdata=[[s.state, s.code, s.km] for s in STATIONS],
        hovertemplate="<b>%{text}</b> (%{customdata[1]})<br>%{customdata[0]}<br>"
                      "About %{customdata[2]:.0f} km from Karwar<extra></extra>"))
    figure.update_layout(
        map={"style": "carto-darkmatter", "center": {"lat": 15.045, "lon": 74.10}, "zoom": 9.1},
        showlegend=False, height=520, margin={"l": 0, "r": 0, "t": 0, "b": 0}, paper_bgcolor=theme.PAGE)
    return figure


def time_distance(timetable: Timetable, title: str, conflicts: bool = False) -> go.Figure:
    """The chart real railways use: each line is a train, time runs left to right."""
    figure = go.Figure()
    waits_x, waits_y, waits_text = [], [], []
    for northbound, colour, name in ((True, theme.GA, "Northbound train"), (False, theme.FA, "Southbound train")):
        first = True
        for j in timetable.journeys:
            if j.train.northbound != northbound:
                continue
            x, y, text = [], [], []
            for m in j.movements:
                for minute, station in ((m.enter, m.from_station), (m.exit, m.to_station)):
                    x.append(minute)
                    y.append(STATIONS[station].km)
                    text.append(f"Train {j.train.number}<br>{STATIONS[station].name} at {to_clock(minute)}")
                if m.wait:
                    km = STATIONS[m.from_station].km
                    waits_x += [m.ready, m.enter, None]
                    waits_y += [km, km, None]
                    waits_text += [f"Train {j.train.number} waits {m.wait} min at "
                                   f"{STATIONS[m.from_station].name}"] * 2 + [""]
            figure.add_trace(go.Scatter(x=x, y=y, mode="lines", line={"color": colour, "width": 2.5},
                                        name=name, legendgroup=name, showlegend=first, text=text,
                                        hovertemplate="%{text}<extra></extra>"))
            figure.add_annotation(x=x[0], y=y[0], text=str(j.train.number), showarrow=False,
                                  yshift=-13 if northbound else 13, font={"size": 13, "color": theme.TEXT})
            first = False
    if waits_x:
        figure.add_trace(go.Scatter(x=waits_x, y=waits_y, mode="lines", line={"color": theme.WAIT, "width": 7},
                                    name="Waiting at a station", text=waits_text,
                                    hovertemplate="%{text}<extra></extra>"))
    if conflicts:
        found = find_conflicts(timetable)
        # Mark the middle of the shared section at the moment both trains claim it.
        figure.add_trace(go.Scatter(
            x=[(c.start + c.end) / 2 for c in found],
            y=[(STATIONS[c.section].km + STATIONS[c.section + 1].km) / 2 for c in found],
            mode="markers", marker={"symbol": "x", "size": 13, "color": theme.WARN,
                                    "line": {"width": 1, "color": theme.CARD}},
            name="Conflict", text=[c.text for c in found], hovertemplate="%{text}<extra></extra>"))
    style(figure, title, 430)
    low = min(m.enter for j in timetable.journeys for m in j.movements)
    high = max(j.arrival for j in timetable.journeys)
    ticks = list(range(low // 30 * 30, high + 30, 30))
    figure.update_xaxes(title="Time of day", tickvals=ticks, ticktext=[to_clock(t) for t in ticks],
                        range=[low - 8, high + 8])
    figure.update_yaxes(title=None, tickvals=[s.km for s in STATIONS], ticktext=[s.name for s in STATIONS],
                        range=[-5, STATIONS[-1].km + 5])
    return figure


def corridor_strip() -> str:
    """Small static corridor drawing (SVG, works offline)."""
    total = STATIONS[-1].km
    parts = []
    for s in STATIONS:
        x = 60 + s.km / total * 1080
        parts.append(
            f'<circle cx="{x:.0f}" cy="48" r="9" fill="#fff" stroke="{theme.GA}" stroke-width="4"/>'
            f'<text x="{x:.0f}" y="26" fill="{theme.TEXT}" font-size="19" font-weight="700" '
            f'text-anchor="middle">{s.name}</text>'
            f'<text x="{x:.0f}" y="82" fill="{theme.MUTED}" font-size="15" text-anchor="middle">{s.state}</text>')
    return theme.svg_card(
            f'<svg viewBox="0 0 1200 92"><line x1="60" y1="48" x2="1140" y2="48" '
            f'stroke="{theme.GA}" stroke-width="6"/><line x1="60" y1="48" x2="1140" y2="48" stroke="{theme.CARD}" '
            f'stroke-width="2" stroke-dasharray="8 8"/>{"".join(parts)}</svg>',
            "Corridor from Karwar to Madgaon")
