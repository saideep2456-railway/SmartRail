"""PDF reports. All numbers and charts come from the experiment passed in."""
from datetime import date
from io import BytesIO
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import (CondPageBreak, Image, KeepTogether, PageBreak, Paragraph, SimpleDocTemplate, Spacer,
                                Table, TableStyle)

from analysis.metrics import METRIC_LABELS, improvement_text
from analysis.statistics import ALPHA, SUCCESS_MARGIN, format_p, interpret, summary_table
from analysis.verdict import INCONCLUSIVE, MINIMUM_GAP, NAMES, conclusion, explanation, scenario_rows, strengths
from railway.stations import STATIONS
from railway.train_data import SCENARIOS, to_clock

from . import report_charts as charts

TITLE = ("SMART RAIL: Comparative Performance Analysis of Genetic Algorithm and Firefly Algorithm "
         "for Railway Train Scheduling Optimization")
STUDENT_FIELDS = {"name": "Student name", "usn": "USN", "college": "College", "department": "Department",
                  "subject": "Subject", "faculty": "Faculty name", "year": "Academic year"}
NAVY, RULE = colors.HexColor("#12315c"), colors.HexColor("#c9d3e2")
WIDTH = A4[0] - 4.4 * cm

REFERENCES = [
    "J. H. Holland, <i>Adaptation in Natural and Artificial Systems</i>. University of Michigan Press, 1975.",
    "D. E. Goldberg, <i>Genetic Algorithms in Search, Optimization, and Machine Learning</i>. Addison-Wesley, 1989.",
    "X.-S. Yang, “Firefly algorithms for multimodal optimization,” in <i>Stochastic Algorithms: Foundations and "
    "Applications (SAGA 2009)</i>, Lecture Notes in Computer Science, vol. 5792. Springer, 2009, pp. 169–178.",
    "H. B. Mann and D. R. Whitney, “On a test of whether one of two random variables is stochastically larger than "
    "the other,” <i>The Annals of Mathematical Statistics</i>, vol. 18, no. 1, pp. 50–60, 1947.",
    "A. Higgins, E. Kozan and L. Ferreira, “Optimal scheduling of trains on a single line track,” "
    "<i>Transportation Research Part B</i>, vol. 30, no. 2, pp. 147–161, 1996.",
    "J.-F. Cordeau, P. Toth and D. Vigo, “A survey of optimization models for train routing and scheduling,” "
    "<i>Transportation Science</i>, vol. 32, no. 4, pp. 380–404, 1998.",
    "Wikipedia articles on Konkan Railway and on Karwar, Asnoti, Loliem, Canacona, Balli and Madgaon Junction "
    "railway stations (station order, coordinates and approximate distances).",
]


def _styles() -> dict:
    base = getSampleStyleSheet()["Normal"]
    body = ParagraphStyle("body", base, fontName="Times-Roman", fontSize=11, leading=15.5, alignment=TA_JUSTIFY,
                          spaceAfter=7)
    return {
        "body": body,
        "bullet": ParagraphStyle("bullet", body, leftIndent=16, bulletIndent=4, spaceAfter=3),
        "h1": ParagraphStyle("h1", base, fontName="Helvetica-Bold", fontSize=14.5, leading=19, textColor=NAVY,
                             spaceBefore=13, spaceAfter=6, keepWithNext=1),
        "h2": ParagraphStyle("h2", base, fontName="Helvetica-Bold", fontSize=11.5, leading=15, textColor=NAVY,
                             spaceBefore=6, spaceAfter=4, keepWithNext=1),
        "cell": ParagraphStyle("cell", base, fontName="Helvetica", fontSize=8.5, leading=10.5),
        "head": ParagraphStyle("head", base, fontName="Helvetica-Bold", fontSize=8.5, leading=10.5,
                               textColor=colors.white),
        "caption": ParagraphStyle("caption", base, fontName="Times-Italic", fontSize=9.5, leading=12,
                                  alignment=TA_CENTER, spaceAfter=9),
        "formula": ParagraphStyle("formula", base, fontName="Courier", fontSize=9.5, leading=14, leftIndent=14,
                                  spaceAfter=7, backColor=colors.HexColor("#f2f5fa"), borderPadding=4, spaceBefore=4),
        "cover": ParagraphStyle("cover", base, fontName="Helvetica-Bold", fontSize=20, leading=27,
                                alignment=TA_CENTER, textColor=NAVY),
        "centre": ParagraphStyle("centre", base, fontName="Helvetica", fontSize=12, leading=18, alignment=TA_CENTER),
    }


class _Writer:
    """Tiny helper that collects the pieces of a document."""

    def __init__(self):
        self.s = _styles()
        self.story = []
        self.sections = self.figures = self.tables = 0

    def heading(self, text: str, numbered: bool = True, space: float = 3.2) -> None:
        """`space` = centimetres that must be free, so a heading never stands alone."""
        if numbered:
            self.sections += 1
            text = f"{self.sections}. {text}"
        self.story += [CondPageBreak(space * cm), Paragraph(text, self.s["h1"])]

    def sub(self, text: str) -> None:
        self.story.append(Paragraph(text, self.s["h2"]))

    def text(self, *paragraphs: str) -> None:
        self.story += [Paragraph(p, self.s["body"]) for p in paragraphs]

    def bullets(self, items) -> None:
        self.story += [Paragraph(i, self.s["bullet"], bulletText="•") for i in items]
        self.story.append(Spacer(1, 5))

    def formula(self, text: str) -> None:
        self.story.append(Paragraph(text, self.s["formula"]))

    def table(self, headers, rows, caption: str, widths=None) -> None:
        self.tables += 1
        data = [[Paragraph(str(h), self.s["head"]) for h in headers]]
        data += [[Paragraph(str(c), self.s["cell"]) for c in row] for row in rows]
        widths = [w * WIDTH / sum(widths) for w in widths] if widths else [WIDTH / len(headers)] * len(headers)
        grid = Table(data, colWidths=widths, repeatRows=1)
        grid.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), NAVY), ("GRID", (0, 0), (-1, -1), 0.5, RULE),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f4f7fb")]),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("TOPPADDING", (0, 0), (-1, -1), 3.5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 3.5)]))
        self.story.append(KeepTogether([grid, Spacer(1, 4), Paragraph(f"Table {self.tables}. {caption}",
                                                                     self.s["caption"])]))

    def figure(self, images: list, caption: str) -> None:
        self.figures += 1
        pictures = []
        for image in images:
            picture = Image(image)
            scale = WIDTH / len(images) / picture.imageWidth
            picture.drawWidth, picture.drawHeight = picture.imageWidth * scale, picture.imageHeight * scale
            pictures.append(picture)
        row = Table([pictures], colWidths=[WIDTH / len(images)] * len(images))
        row.setStyle(TableStyle([("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 0)]))
        self.story.append(KeepTogether([row, Paragraph(f"Figure {self.figures}. {caption}", self.s["caption"])]))

    def build(self, title: str) -> bytes:
        def footer(canvas, document):
            canvas.saveState()
            canvas.setFont("Helvetica", 8)
            canvas.setFillColor(colors.HexColor("#5a6a80"))
            canvas.drawString(2.2 * cm, 1.2 * cm, "SmartRail – fictional trains on a real station corridor")
            canvas.drawRightString(A4[0] - 2.2 * cm, 1.2 * cm, f"Page {document.page}")
            canvas.restoreState()
        buffer = BytesIO()
        SimpleDocTemplate(buffer, pagesize=A4, leftMargin=2.2 * cm, rightMargin=2.2 * cm, topMargin=2 * cm,
                          bottomMargin=2 * cm, title=title, author="SmartRail").build(
            self.story, onFirstPage=footer, onLaterPages=footer)
        return buffer.getvalue()


# --- Parts used by both documents -------------------------------------------

def _comparison_table(w: _Writer, verdict) -> None:
    rows = []
    for key, label in METRIC_LABELS.items():
        if key == "cost":
            start, ga, fa = verdict.initial_cost, verdict.best_costs["GA"], verdict.best_costs["FA"]
        else:
            start, ga, fa = (getattr(m, key) for m in
                             (verdict.initial, verdict.best_metrics["GA"], verdict.best_metrics["FA"]))
        digits = 1 if key == "cost" else 0
        rows.append([label, f"{start:.{digits}f}", f"{ga:.{digits}f}", f"{fa:.{digits}f}",
                     improvement_text(start, ga), improvement_text(start, fa)])
    w.table(["Metric", "Initial", "GA", "FA", "GA change", "FA change"], rows,
            "Initial timetable against the best run of each algorithm.", [2.2, 1, 1, 1, 1.5, 1.5])


def _score_table(w: _Writer, verdict) -> None:
    rows = []
    for m in verdict.metrics:
        digits = 3 if m.unit == "s" else 2
        rows.append([m.label + (f" ({m.unit})" if m.unit in ("min", "s") else ""),
                     f"{m.weight:.0%}" if m.weight else "–", f"{m.ga:.{digits}f}", f"{m.fa:.{digits}f}",
                     f"{m.ga_score:.1f}" if m.weight else "–", f"{m.fa_score:.1f}" if m.weight else "–", m.winner])
    rows.append(["<b>Overall score</b>", "100%", "", "", f"<b>{verdict.scores['GA']:.1f}</b>",
                 f"<b>{verdict.scores['FA']:.1f}</b>", ""])
    w.table(["Average over all runs (lower is better)", "Weight", "GA", "FA", "GA points", "FA points", "Better"],
            rows, "Metric winners and weighted performance score.", [2.8, 1, 1.1, 1.1, 1.1, 1.1, 0.9])


def _statistics_table(w: _Writer, experiment) -> None:
    summary = summary_table(experiment.runs)
    w.table(["Final scheduling cost", "GA", "FA"],
            [[n, f"{r['GA']:.2f}", f"{r['FA']:.2f}"] for n, r in summary.iterrows()],
            f"Statistics of {experiment.config.runs} independent runs per algorithm.", [2, 1, 1])


def _timetable(w: _Writer, verdict) -> None:
    rows = [[j.train.number, escape(j.train.name), j.train.route.replace("→", "–"), to_clock(j.train.departure),
             to_clock(j.departure), to_clock(j.train.arrival), to_clock(j.arrival), b.delay, j.delay, j.waiting,
             "Delayed" if j.delay else "On time"] for j, b in zip(verdict.best_timetable.journeys, verdict.initial_timetable.journeys)]
    w.table(["Train", "Name", "Route", "Old dep.", "New dep.", "Old arr.", "New arr.", "Old delay", "New delay", "Wait",
             "Status"], rows, "Best feasible optimized timetable (delay and waiting in minutes).",
            [1, 1.95, 1.9, .95, .95, .95, .95, .98, .98, .92, 1.25])


def _verdict_text(w: _Writer, verdict) -> None:
    if verdict.winner:
        w.text(f"<b>Winning algorithm: {NAMES[verdict.winner]}.</b> {verdict.reason}")
        w.bullets(strengths(verdict, verdict.winner))
    else:
        w.text(f"<b>Result: no clear winner.</b> {INCONCLUSIVE} {verdict.reason}")
        w.bullets(f"{NAMES[k]}: {'; '.join(strengths(verdict, k)) or 'no metric clearly better'}." for k in NAMES)


def _bar_figures(w: _Writer, experiment, verdict) -> None:
    runs = experiment.runs
    means = {k: runs[runs["algorithm"] == k].mean(numeric_only=True) for k in NAMES}
    w.figure([charts.bar_chart({"Initial": verdict.initial.delay, "GA": verdict.best_metrics["GA"].delay,
                                "FA": verdict.best_metrics["FA"].delay}, "Total delay (best run)", "Minutes"),
              charts.bar_chart({"Initial": verdict.initial.waiting, "GA": verdict.best_metrics["GA"].waiting,
                                "FA": verdict.best_metrics["FA"].waiting}, "Waiting time (best run)", "Minutes")],
             "Delay and waiting time before and after optimization.")
    w.figure([charts.bar_chart({k: means[k]["cost"] for k in NAMES}, "Average final cost", "Cost", 1),
              charts.bar_chart({k: means[k]["seconds"] for k in NAMES}, "Average execution time", "Seconds", 2)],
             "Fitness and execution time, averaged over all runs.")


# --- Public documents -------------------------------------------------------

def comparison_pdf(experiment, verdict) -> bytes:
    """Short performance comparison."""
    w, config = _Writer(), experiment.config
    w.heading("SmartRail Performance Comparison", numbered=False)
    w.text(f"Scenario: {escape(config.scenario)}. {len(config.problem.trains)} fictional trains, "
           f"{config.runs} independent runs per algorithm, {config.budget:,} evaluations per run. "
           f"Completed {experiment.created}.")
    _verdict_text(w, verdict)
    _comparison_table(w, verdict)
    _score_table(w, verdict)
    _statistics_table(w, experiment)
    w.text(escape(interpret(verdict.test, config.runs)))
    w.figure([charts.convergence_chart(experiment)], "Average convergence of both algorithms.")
    _bar_figures(w, experiment, verdict)
    w.figure([charts.score_bars(verdict)], "Performance score by metric.")
    _timetable(w, verdict)
    return w.build("SmartRail Performance Comparison")


def academic_pdf(experiment, verdict, student: dict[str, str], all_results=()) -> bytes:
    """Full AAT report. `all_results` adds a table that compares the scenarios."""
    w, config, problem = _Writer(), experiment.config, experiment.config.problem
    trains, weights = problem.trains, problem.weights
    best = verdict.best_metrics[verdict.best_source]
    outcome = (f"The {NAMES[verdict.winner]} performed better under the tested conditions." if verdict.winner
               else INCONCLUSIVE)

    # 1. Cover
    w.story += [Spacer(1, 2.6 * cm), Paragraph(TITLE, w.s["cover"]), Spacer(1, 0.6 * cm),
                Paragraph("An Interactive Railway Simulation Based on the Karwar–Goa Konkan Railway Corridor",
                          w.s["centre"]), Spacer(1, 1.2 * cm),
                Paragraph("AAT Project Report", w.s["centre"]), Spacer(1, 1 * cm)]
    details = Table([[Paragraph(f"<b>{label}</b>", w.s["cell"]),
                      Paragraph(escape(student.get(key, "").strip()) or "________________________", w.s["cell"])]
                     for key, label in STUDENT_FIELDS.items()], colWidths=[4.2 * cm, 8.8 * cm], rowHeights=0.85 * cm)
    details.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.5, RULE), ("VALIGN", (0, 0), (-1, -1), "MIDDLE")]))
    w.story += [details, Spacer(1, 1 * cm), Paragraph(f"{date.today():%d %B %Y}", w.s["centre"]), PageBreak()]

    w.heading("Abstract")
    w.text(f"This report compares the Genetic Algorithm (GA) and the Firefly Algorithm (FA) on one railway scheduling "
           f"problem: re-timing {len(trains)} fictional trains on the single-track Karwar–Madgaon corridor of the "
           f"Konkan Railway. Both algorithms adjust departure times and use the same safety rules, cost function and "
           f"budget of {config.budget:,} timetable evaluations per run. Over {config.runs} independent runs each, the "
           f"best timetable changed total delay from {verdict.initial.delay} to {best.delay} minutes and waiting time "
           f"from {verdict.initial.waiting} to {best.waiting} minutes, with no scheduling conflicts. {outcome}")

    w.heading("Introduction")
    w.text("On a single-track railway, trains in both directions share one line. Trains can meet or overtake only at "
           "stations. Small changes in departure time can therefore decide whether a train runs freely or waits for "
           "a long time. The number of possible timetables is too large to test one by one, so search algorithms "
           "inspired by nature are a practical choice.",
           "SmartRail is an interactive Python application that demonstrates this problem, solves it with two "
           "algorithms, and compares them using repeated experiments.")

    w.heading("Problem statement")
    w.text(f"Given {len(trains)} trains with planned departures, routes, running times and priorities, find departure "
           "adjustments that reduce delay and waiting. Only one train may occupy a single-track section at a time, and "
           f"the section must stay clear for {problem.gap} minutes before the next train enters.")

    w.heading("Objectives")
    w.bullets(["Model a simple but valid single-track railway corridor with real stations.",
               "Implement GA and an integer version of FA from scratch.",
               "Compare both under identical conditions with repeated independent runs.",
               "Identify the better algorithm only when the evidence supports it.",
               "Present the results so that a non-specialist can understand them."])

    w.heading("Railway corridor description")
    w.text("The corridor has six real stations. Running from south to north, the line passes Karwar and Asnoti in "
           "Karnataka, then Loliem, Canacona, Balli and Madgaon in Goa. The distances are approximate.")
    w.table(["Station", "Code", "State", "Latitude", "Longitude", "km from Karwar"],
            [[s.name, s.code, s.state, f"{s.lat:.4f}", f"{s.lon:.4f}", f"{s.km:.1f}"] for s in STATIONS],
            "Stations of the simulated corridor.")
    w.text("All trains below are fictional. They are not Indian Railways services.")
    w.table(["Train", "Name", "Type", "Route", "Departure", "Arrival", "Priority"],
            [[t.number, escape(t.name), t.kind, t.route.replace("→", "–"), to_clock(t.departure),
              to_clock(t.arrival), t.priority] for t in trains],
            "Initial experimental timetable (priority 1 goes first).", [.8, 2, 1.2, 2, 1.1, 1, .9])

    w.heading("Genetic Algorithm")
    w.text("GA copies the idea of natural evolution. A chromosome is a list of whole numbers, one per train: the "
           "minutes by which its departure is moved.")
    w.bullets([f"<b>Initial population:</b> {config.population} random timetables, including the original one.",
               f"<b>Selection:</b> {config.ga.tournament} timetables compete and the best becomes a parent.",
               f"<b>Crossover:</b> with probability {config.ga.crossover:g}, each train's departure comes from either "
               "parent (uniform crossover).",
               f"<b>Mutation:</b> each departure changes with probability {config.ga.mutation:g}, usually by at most "
               f"{config.ga.small_change} minutes.",
               f"<b>Elitism:</b> the best {config.ga.elitism} timetables are kept unchanged.",
               "<b>Replacement:</b> the children form the next generation, and the best solution is always recorded."])

    w.heading("Firefly Algorithm")
    w.text("FA copies the way fireflies are attracted to light. Each timetable is a firefly, and a lower cost means a "
           "brighter light. Dimmer fireflies move towards every brighter one. The standard algorithm works with "
           "continuous values, so it was adapted to whole minutes:")
    w.bullets([f"<b>Distance</b> is the root-mean-square difference between two timetables divided by the allowed range, "
               "so it always lies between 0 and 1.",
               f"<b>Attractiveness</b> falls with distance (beta = {config.fa.beta:g}, gamma = {config.fa.gamma:g}).",
               f"<b>Random movement</b> starts at {config.fa.alpha:.0%} of the allowed range and shrinks by "
               f"{1 - config.fa.cooling:.0%} every iteration.",
               "<b>Random rounding:</b> 4.3 becomes 4 with 70% probability and 5 with 30%. The expected position is "
               "unchanged, so small attractions are not lost.",
               "<b>Limits:</b> positions outside the allowed range are moved back to its edge.",
               "<b>The brightest firefly</b> accepts a random step only if it is not worse."])
    w.text("FA has no selection, crossover or generation replacement. Each firefly keeps its identity and moves "
           "through the space of timetables, which is a different search mechanism from GA.")

    w.heading("Mathematical formulation")
    w.text(f"Let x<sub>i</sub> be the departure change of train i, a whole number from {problem.earliest} to "
           f"{problem.latest} minutes. The objective is to minimize:")
    w.formula(f"Cost = {weights.delay:g} x Delay + {weights.waiting:g} x Waiting + {weights.conflict:g} x Conflicts "
              f"+ {weights.completion:g} x Completion")
    w.bullets(["<b>Delay:</b> sum over trains of max(0, actual arrival − original planned arrival).",
               "<b>Waiting:</b> total minutes trains stand at stations because the next section is not free.",
               "<b>Conflicts:</b> pairs of trains that claim one section at the same time or without the safety gap.",
               "<b>Completion:</b> minutes from the first planned departure to the last arrival."])
    w.text("Hard safety constraint, for any two trains a and b that use the same section, with a entering first:")
    w.formula(f"enter(b) >= exit(a) + {problem.gap} minutes")
    w.text("The Firefly movement of timetable i towards a brighter timetable j is:")
    w.formula("x_i = x_i + beta * exp(-gamma * r^2) * (x_j - x_i), then + alpha * range * N(0, 1), then rounding")

    w.heading("System architecture", space=8)
    w.text("The code is divided into small modules, each with one responsibility.")
    w.table(["Module", "Responsibility"], [
        ["railway", "Stations, fictional trains, track sections, dispatcher and independent safety validator"],
        ["algorithms", "Shared problem and cost, Genetic Algorithm, Firefly Algorithm"],
        ["simulation", "Live optimization, train movement, repeated experiments and SQLite history"],
        ["analysis", "Metrics, descriptive statistics, Mann–Whitney test, scoring and verdict"],
        ["visualization / views", "Animated corridor, charts and Streamlit pages"],
        ["reports", "PDF generation"]], "Modules of SmartRail.", [1.2, 4])

    w.heading("Methodology")
    w.text("A dispatcher converts departure changes into a timetable. It moves through time, lets a train enter a "
           "section only when the section is free, and otherwise keeps the train at the station. When several trains "
           "wait for one section, the higher-priority train goes first. Every timetable is therefore feasible, and a "
           "separate validator checks the final results again.",
           f"Fairness was protected in four ways: the same trains and rules, the same cost function, exactly "
           f"{config.budget:,} evaluations per run, and alternating execution order. The two algorithms used different "
           "random seeds, so that their results are independent samples. Default settings were chosen by testing 12 "
           "combinations per algorithm with separate random seeds that are not used in this report.")

    w.heading("Simulation environment")
    w.text("The system is written in Python with NumPy, Pandas, SciPy, Streamlit, Plotly, Matplotlib and ReportLab. "
           "Execution times depend on the computer and should only be compared with each other. "
           f"These experiments were completed on {experiment.created}.")

    w.heading("Experimental scenarios")
    w.table(["Scenario", "Trains", "Safety gap", "Description"],
            [[s.title, len(s.trains), f"{s.gap} min", s.summary] for s in SCENARIOS.values()],
            "Scenarios available in SmartRail.", [1.5, .7, .9, 3])
    w.text(f"This report covers <b>{escape(config.scenario)}</b> with {len(trains)} trains, a population of "
           f"{config.population}, {config.iterations} iterations and {config.runs} runs per algorithm.")

    w.heading("Results")
    w.text("Initial conflicts are counted in the printed plan. Initial delay, waiting and completion are what happens "
           "when that plan is operated safely without optimization.")
    _timetable(w, verdict)
    w.figure([charts.time_distance_chart(verdict.initial_timetable, "Initial timetable, operated safely")],
             "Initial timetable. Each line is one train.")
    w.figure([charts.time_distance_chart(verdict.best_timetable, "Best optimized timetable")],
             "Best optimized timetable. Trains meet only at stations.")

    w.heading("Graphs", space=10)
    w.text("All graphs show measured values from the completed runs.")
    w.figure([charts.convergence_chart(experiment)], "Average convergence of both algorithms.")
    _bar_figures(w, experiment, verdict)
    w.figure([charts.spread_chart(experiment)], "Results of all independent runs.")

    w.heading("Comparison tables", space=7)
    _comparison_table(w, verdict)
    _score_table(w, verdict)
    w.text("Points for one metric = 100 × (better value + c) ÷ (own value + c), where c = 1 (0 for execution time) "
           "prevents division by zero. Consistency is the standard deviation of the final cost. Metrics within 1% "
           "count as a tie. Safety is a condition for winning and is not part of the score.")
    w.figure([charts.score_bars(verdict)], "Performance score by metric.")
    if len(all_results) > 1:
        w.text("The same comparison was completed for the standard scenarios below. Delay and waiting show the initial "
               "and the best optimized value in minutes.")
        headers, rows = scenario_rows(all_results)
        rows = [[escape(c).replace("→", "to") for c in row] for row in rows]
        w.table(headers, rows, "Results of all completed scenarios (costs are averages of all runs).",
                [1.7, .8, 1.15, 1.15, .8, .8, 1.05, .8, .8, 1.35])

    w.heading("Statistical analysis", space=8)
    _statistics_table(w, experiment)
    w.text(f"A run counts as successful if it ends within {SUCCESS_MARGIN:.0%} of the best cost found by either "
           f"algorithm. The two-sided Mann–Whitney U test on the final costs gave U = {verdict.test.statistic:.1f}, "
           f"{escape(format_p(verdict.test.p_value))}, at a significance level of {ALPHA}. "
           f"{escape(interpret(verdict.test, config.runs))}")

    w.heading("Discussion")
    _verdict_text(w, verdict)
    w.text(f"A winner is declared only if its score leads by at least {MINIMUM_GAP:.0f} point and its cost advantage is "
           "statistically significant.")
    for question, answer in explanation(experiment, verdict)[1:]:
        w.text(f"<b>{escape(question)}</b> {escape(answer)}")

    w.heading("Advantages and limitations")
    w.sub("Advantages")
    w.bullets(["Every timetable respects the single-track safety rule.",
               "Both algorithms receive an equal evaluation budget and the same objective.",
               "Results are repeatable because all random seeds are fixed and recorded."])
    w.sub("Limitations")
    w.bullets(["Trains and times are fictional, and distances are approximate.",
               "Stations are assumed to have enough loop tracks for all waiting trains.",
               "Running times are fixed; weather, failures and signalling details are not modelled.",
               "Only departure times are optimized. Meeting points follow from the dispatcher's priority rule.",
               f"Delay is measured against the original plan, and trains may leave up to {max(0, -problem.earliest)} "
               "minutes early, which contributes to the delay reduction.",
               "Other weights, settings or timetables could change the comparison."])

    w.heading("Conclusion")
    w.text(*(escape(p) for p in conclusion(experiment, verdict)))

    w.heading("References")
    w.story += [Paragraph(f"[{i}] {r}", ParagraphStyle("ref", w.s["body"], leftIndent=20, firstLineIndent=-20,
                                                       alignment=0)) for i, r in enumerate(REFERENCES, 1)]
    return w.build("SmartRail AAT Report")
