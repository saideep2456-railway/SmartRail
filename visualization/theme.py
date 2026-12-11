"""Colours and styles shared by every page and chart."""
from base64 import b64encode

PAGE = "#0a1526"
CARD = "#12213a"
EDGE = "#24395c"
TEXT = "#eaf1fb"
MUTED = "#9db0cc"

# One fixed colour per algorithm, everywhere in the application.
GA = "#338ced"
FA = "#00a888"
INITIAL = "#8494ad"
SERIES = {"Initial": INITIAL, "GA": GA, "FA": FA}
FULL_NAMES = {"Initial": "Initial timetable", "GA": "Genetic Algorithm", "FA": "Firefly Algorithm"}

# Train states (always shown together with a word, never colour alone).
MOVING = "#338ced"
GOOD = "#2fbf5b"
BAD = "#ef5b5b"
WAIT = "#f2b705"
DONE = "#7c8ba3"
WARN = "#f08a3c"

LEGEND = [("Train moving", MOVING), ("On time", GOOD), ("Delayed", BAD),
          ("Waiting", WAIT), ("Journey completed", DONE)]


def svg_card(svg: str, label: str) -> str:
    """Card holding an SVG drawing. Sent as an image because Streamlit removes inline SVG."""
    svg = svg.replace("<svg ", '<svg xmlns="http://www.w3.org/2000/svg" font-family="Segoe UI, Arial, sans-serif" ', 1)
    data = b64encode(svg.encode()).decode()
    return f'<div class="sr-card"><img alt="{label}" width="100%" src="data:image/svg+xml;base64,{data}"></div>'


def rgba(colour: str, opacity: float) -> str:
    r, g, b = (int(colour[i:i + 2], 16) for i in (1, 3, 5))
    return f"rgba({r},{g},{b},{opacity})"


CSS = f"""
<style>
.block-container {{padding-top: 4.2rem; padding-bottom: 3rem; max-width: 1320px;}}
h1, h2, h3 {{letter-spacing: -0.01em;}}
.sr-hero {{background: linear-gradient(120deg, #0f2747 0%, #0d3550 60%, #0b4a4c 100%);
  border: 1px solid {EDGE}; border-radius: 16px; padding: 22px 28px;}}
.sr-hero h1 {{margin: 0; font-size: 2.1rem; font-weight: 800; color: #fff; padding: 0;}}
.sr-hero p {{margin: 6px 0 0; color: #c9d8ee; font-size: 1.05rem;}}
.sr-chips {{display: flex; flex-wrap: wrap; gap: 8px; margin-top: 14px;}}
.sr-chip {{background: rgba(255,255,255,.09); border: 1px solid rgba(255,255,255,.16); color: #eaf1fb;
  border-radius: 999px; padding: 4px 14px; font-size: .92rem;}}
.sr-grid {{display: grid; gap: 14px; grid-template-columns: repeat(auto-fit, minmax(165px, 1fr));}}
.sr-card {{background: {CARD}; border: 1px solid {EDGE}; border-radius: 14px; padding: 16px 18px; color: {TEXT};}}
.sr-card h4 {{margin: 0 0 6px; padding: 0; font-size: 1.08rem; color: {TEXT};}}
.sr-card p {{margin: 4px 0; color: {MUTED}; font-size: .98rem; line-height: 1.45;}}
.sr-label {{color: {MUTED}; font-size: .95rem;}}
.sr-value {{white-space: nowrap; font-size: 1.65rem; font-weight: 750; line-height: 1.2; color: {TEXT};}}
.sr-note {{color: {MUTED}; font-size: .9rem;}}
.sr-good {{color: {GOOD}; font-weight: 650;}} .sr-bad {{color: {BAD}; font-weight: 650;}}
.sr-table {{width: 100%; border-collapse: collapse; font-size: .98rem; color: {TEXT};}}
.sr-table th {{text-align: left; color: {MUTED}; font-weight: 600; padding: 9px 12px; border-bottom: 1px solid {EDGE};}}
.sr-table td {{white-space: nowrap; padding: 8px 10px; border-bottom: 1px solid rgba(36,57,92,.6);}}
.sr-table td.num, .sr-table th.num {{text-align: right; font-variant-numeric: tabular-nums;}}
.sr-table tr.total td {{font-weight: 750; border-top: 2px solid {EDGE};}}
.sr-best {{background: rgba(47,191,91,.16); border-radius: 6px; padding: 2px 8px; font-weight: 700;}}
.sr-scroll {{overflow-x: auto; background: {CARD}; border: 1px solid {EDGE}; border-radius: 14px; padding: 4px 8px;}}
.sr-dot {{display: inline-block; width: 11px; height: 11px; border-radius: 50%; margin-right: 7px;}}
.sr-winner {{border-radius: 18px; padding: 26px 30px; color: #fff; border: 1px solid rgba(255,255,255,.25);}}
.sr-winner .big {{font-size: 2.3rem; font-weight: 850; margin: 2px 0 6px; line-height: 1.15;}}
.sr-winner ul {{margin: 8px 0 0 1.1rem; padding: 0; font-size: 1.05rem; line-height: 1.7;}}
</style>
"""
