"""Build the CFO memo, full report and AI judgment report (Markdown and PDF).

Run from the project root:  python scripts/build_reports.py
Headline, scenario and table figures are read from the validated outputs."""
import json
import sys
from pathlib import Path
from xml.sax.saxutils import escape

import pandas as pd
from pypdf import PdfReader
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import (PageBreak, Paragraph, Preformatted, SimpleDocTemplate, Spacer,
                                Table, TableStyle)

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.dashboard.decision import fee_gain, scenarios  # noqa: E402
from src.dashboard.experiment import PRIMARY, readable_p  # noqa: E402
from src.dashboard.metrics import load_tables  # noqa: E402
from src.dashboard.questions import load_answers  # noqa: E402

REPORTS = ROOT / "reports"
REPO = "https://github.com/kaustubh-pawar-dev/zippto-night-owl-analytics"
LIVE = "https://zippto-night-owl-analytics-2tqxtnhideyjhfr8pfd5w7.streamlit.app/"


def money(value: float) -> str:
    return f"{'-' if value < 0 else ''}INR {abs(value):,.0f}"


def memo_blocks() -> list:
    answers = json.loads((ROOT / "outputs/business_answers/headline_answers.json").read_text("utf-8"))
    cube, night = load_tables()
    choice = list(scenarios(cube, night).values())
    cm = answers["Q6 CM per order"]
    city = answers["Q7 CM per night order"]
    even = pd.read_csv(ROOT / "outputs/economics/profit_break_even.csv").iloc[0]
    margin = pd.read_csv(ROOT / "outputs/experiments/experiment_results.csv").set_index("metric")
    margin_change = margin.loc["All margin per assigned customer", "rel_lift_pct"]
    return [
        ("h1", "CFO memo: Zippto Night Owl"),
        ("p", "Decision requested: change night delivery. Do not keep it as it is. "
              "Basis: 28 September to 22 November 2026 (8 weeks), delivered orders."),
        ("h2", "Evidence"),
        ("bullets", [
            f"A night order loses INR {-cm['night']:.2f} of contribution margin; a day order makes "
            f"INR {cm['day']:.2f}. Night delivery lost {money(-choice[0])} in total.",
            f"Losses are concentrated: Hyderabad {city['Hyderabad']:.2f} and Gurugram "
            f"{city['Gurugram']:.2f} INR per night order, against Mumbai {city['Mumbai']:.2f} and "
            f"Bengaluru {city['Bengaluru']:.2f}. Break-even needs about "
            f"{even['break_even_orders_per_store_night']:.0f} night orders per store per night once refunded margin is also deducted; "
            f"the average is {even['orders_per_store_night']:.0f}.",
            f"Free delivery raised night orders per user by {answers['Q12 lift %']}% on average, "
            f"but the lift was about zero by week 8 and total margin per assigned customer (after refunds, before store cost) fell "
            f"{-margin_change:.2f}%.",
        ]),
        ("h2", "Actions"),
        ("bullets", [
            "Charge the night delivery fee again.",
            "Close night service in Gurugram and Hyderabad, in stages.",
            "Keep Mumbai and Bengaluru for an 8-week review; stop them if they miss break-even.",
        ]),
        ("h2", "Financial impact over a comparable 8 weeks"),
        ("table", [["Choice", "Night margin", "Change"],
                   ["Keep as it is", money(choice[0]), money(0)],
                   ["Close Gurugram and Hyderabad", money(choice[1]), money(choice[1] - choice[0])],
                   ["Stop everywhere", money(choice[2]), money(choice[2] - choice[0])]]),
        ("p", "Closure figures assume those night orders are lost and day orders do not change. "
              f"Separately, charging everyone the fee would have added about {money(fee_gain(cube))} "
              "(after refunds, if all customers behaved like the control group). Do not add it to "
              "the table."),
        ("h2", "Risks"),
        ("p", "Stopping everywhere saves more on current figures; keeping two cities is a judgement "
              "that the fee can close their gap. Night service may support daytime orders, which "
              "this data cannot measure. Costs come from a single cost sheet."),
        ("h2", "Monitor weekly"),
        ("p", "Night orders per store per night, night margin per order, daytime orders of night "
              "customers in closed and open cities, and night repeat rate."),
    ]


def experiment_detail() -> list:
    """Intervals, p-values, balance and weekly effects, copied from the validated outputs."""
    def read(name):
        return pd.read_csv(ROOT / f"outputs/experiments/{name}.csv")

    results = readable_p(read("experiment_results"), ["p_holm"])
    balance = readable_p(read("balance"), ["p_value", "p_holm"])
    weekly = read("weekly_effects")
    weekly = readable_p(weekly[weekly["metric"] == PRIMARY].sort_values("week"), ["p_value"])
    return [
        ("h3", "Confidence intervals and p-values"),
        ("p", "95% confidence interval of the lift. p-values are Holm-adjusted."),
        ("table", [["Metric", "Lift %", "95% interval (%)", "Adjusted p"]] +
                  [[r.metric, f"{r.rel_lift_pct:.2f}",
                    f"{r.lift_ci_low:.2f} to {r.lift_ci_high:.2f}", r.p_holm]
                   for r in results.itertuples()]),
        ("h3", "Baseline balance before launch"),
        ("table", [["Measure", "Control", "Free", "Std. difference", "p", "Holm p"]] +
                  [[r.metric, f"{r.control:.4f}", f"{r.free_delivery:.4f}",
                    f"{r.std_difference:.4f}", r.p_value, r.p_holm] for r in balance.itertuples()]),
        ("h3", "Weekly effects: night orders per assigned customer"),
        ("p", "Difference is free delivery minus control. p-values are not adjusted."),
        ("table", [["Week", "Control", "Free", "Difference", "95% interval", "Lift %", "p"]] +
                  [[str(r.week), f"{r.control_mean:.4f}", f"{r.treatment_mean:.4f}",
                    f"{r.abs_diff:.4f}", f"{r.ci_low:.4f} to {r.ci_high:.4f}",
                    f"{r.rel_lift_pct:.2f}", r.p_value] for r in weekly.itertuples()]),
    ]


def report_blocks() -> list:
    answers = load_answers()
    experiment = pd.read_csv(ROOT / "outputs/experiments/experiment_results.csv")
    rows = [["Metric", "Control", "Free", "Lift %", "Verdict"]]
    rows += [[r.metric, f"{r.control:.3f}", f"{r.treatment:.3f}", f"{r.rel_lift_pct:.2f}", r.verdict]
             for r in experiment.itertuples()]
    issues = pd.read_csv(ROOT / "outputs/data_quality/issue_log.csv")
    blocks = memo_blocks() + [
        ("page", None), ("h1", "Analytical report"),
        ("p", f"Repository: {REPO}"), ("p", f"Live dashboard: {LIVE}"),
        ("h2", "Method"),
        ("bullets", [
            "Data was cleaned in SQL (DuckDB) and checked separately in pandas.",
            "Night means 00:00 to 03:59 IST. App timestamps without a marker are read as IST and "
            "legacy POS timestamps as UTC.",
            "Net revenue = 22% of (GMV - discount) + delivery fee. Contribution margin also deducts "
            "rider, packaging and night store cost. Store cost covers every night-enabled store on "
            "every night since launch.",
            "A second figure removes the margin on refunded goods.",
        ]),
        ("h2", "Data quality"),
        ("table", [["Issue", "Rows", "Fix"]] +
                  [[r.issue, f"{r.rows_affected:,}", r.fix] for r in issues.itertuples()]),
        ("h2", "Business questions"),
    ]
    for a in answers:
        blocks += [("h3", f"Q{a['number']}. {a['question']}"), ("p", a["answer"]),
                   ("p", f"Caveat: {a['caveat']} SQL: {a['sql']}")]
    blocks += [
        ("p", "Validation: each answer was recomputed in pandas. For Q12 the exact lift is 14.855% "
              "(shown as 14.85%); the check shows 14.86%, which is what dividing the rounded "
              "per-user figures (0.7467 and 0.6501) gives."),
        ("h2", "Experiment"),
        ("p", "Customer-level randomisation, all 42,000 assigned customers, including those with no "
              "orders. Sample ratio test p = 0.339. The joint pre-launch balance test failed "
              "(p = 0.0009); individual differences are small and the adjusted night-order lift is "
              "about 14.9%. The weekly effect fades to about zero by week 8, so the average must not "
              "be projected forward. Margin below is after refunds and before night store cost."),
        ("table", rows),
        *experiment_detail(),
        ("h2", "Limitations"),
        ("bullets", [
            "Eight weeks of night service; demand may not be mature.",
            "No test of service against no service, so effects on daytime orders are unknown.",
            "The dataset has no item-level table and its README does not say if it is real.",
        ]),
        ("h2", "SQL appendix"),
    ]
    for a in answers:
        blocks += [("h3", a["sql"]), ("code", (ROOT / a["sql"]).read_text("utf-8"))]
    return blocks


def ai_blocks() -> list:
    log = (ROOT / "docs/ai_usage_log.md").read_text("utf-8-sig")
    return [
        ("h1", "AI judgment report"),
        ("h2", "Where AI was used"),
        ("p", "An AI assistant (Claude) wrote most of the code: ingestion, cleaning SQL, economics, "
              "experiment statistics, dashboard pages and tests. It drafted the documents, this "
              "report and the CFO recommendation."),
        ("h2", "What I did"),
        ("bullets", [
            "Ran each step on my own machine, ran the tests, and returned the output and screenshots.",
            "Set the working rules: continue the existing project, one step at a time, approval "
            "before changing existing files.",
            "Asked the organisers about sharing derived tables (see DATA_NOTICE.md).",
            "Committed and pushed the work, and deployed the dashboard.",
            "Accepted the AI-drafted CFO recommendation without changes.",
        ]),
        ("h2", "How the work was verified"),
        ("bullets", [
            "SQL results were recomputed in pandas, including the 12 answers and order economics.",
            "Row and GMV reconciliation tracks every row removed during cleaning.",
            "Automated tests, with output saved in docs/evidence.",
            "Dashboard figures were compared with the validated answers.",
        ]),
        ("h2", "An AI error in the dashboard"),
        ("p", "The chart of night orders per customer lost its '5 or more' bar (about 2,000 of 8,968 "
              "customers) because the text labels were treated as numbers. All tests passed. It was "
              "found when the AI reviewed my screenshot. The axis was set to categories and a test "
              "was added."),
        ("h2", "AI errors recorded during the analysis"),
        ("p", "Copied from docs/ai_usage_log.md. 'My' in the log refers to the author."),
        ("code", log),
    ]


STYLES = getSampleStyleSheet()
STYLES["BodyText"].fontSize, STYLES["BodyText"].leading = 9, 11.5


def to_markdown(blocks: list) -> str:
    out = []
    for kind, content in blocks:
        if kind in ("h1", "h2", "h3"):
            out.append("#" * int(kind[1]) + " " + content)
        elif kind == "p":
            out.append(content)
        elif kind == "bullets":
            out.append("\n".join(f"- {item}" for item in content))
        elif kind == "table":
            lines = ["| " + " | ".join(row) + " |" for row in content]
            lines.insert(1, "|" + "---|" * len(content[0]))
            out.append("\n".join(lines))
        elif kind == "code":
            out.append("\n".join("    " + line for line in content.splitlines()))
    return "\n\n".join(out) + "\n"


def to_pdf(blocks: list, path: Path) -> int:
    def para(text, style="BodyText"):
        return Paragraph(escape(str(text)), STYLES[style])

    story = []
    for kind, content in blocks:
        if kind in ("h1", "h2", "h3"):
            story.append(para(content, {"h1": "Heading1", "h2": "Heading2", "h3": "Heading4"}[kind]))
        elif kind == "p":
            story += [para(content), Spacer(1, 4)]
        elif kind == "bullets":
            story += [Paragraph(escape(item), STYLES["BodyText"], bulletText="-") for item in content]
        elif kind == "table":
            width = 515 / len(content[0])
            table = Table([[para(c) for c in row] for row in content],
                          colWidths=[width] * len(content[0]), repeatRows=1)
            table.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                                       ("VALIGN", (0, 0), (-1, -1), "TOP")]))
            story += [table, Spacer(1, 6)]
        elif kind == "code":
            story.append(Preformatted(content, STYLES["Code"], maxLineLength=88, newLineChars=""))
        elif kind == "page":
            story.append(PageBreak())
    SimpleDocTemplate(str(path), pagesize=A4, leftMargin=40, rightMargin=40,
                      topMargin=36, bottomMargin=36).build(story)
    return len(PdfReader(str(path)).pages)


def main() -> None:
    REPORTS.mkdir(exist_ok=True)
    for name, blocks in (("CFO_memo", memo_blocks()), ("Zippto_report", report_blocks()),
                         ("AI_judgment_report", ai_blocks())):
        (REPORTS / f"{name}.md").write_text(to_markdown(blocks), encoding="utf-8")
        pages = to_pdf(blocks, REPORTS / f"{name}.pdf")
        print(f"{name}: {pages} page(s)")
        if name == "CFO_memo" and pages != 1:
            raise SystemExit("The CFO memo must be exactly one page.")


if __name__ == "__main__":
    main()
