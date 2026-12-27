"""Write the issue log and the data quality report from pipeline outputs."""
from pathlib import Path

import pandas as pd

from src.config import Settings


def impact_numbers(settings: Settings) -> dict:
    """Measure what would go wrong if two of the fixes were skipped."""
    staged = pd.read_parquet(settings.processed_dir / "stg_orders.parquet")
    # Sort first so the app record is kept, matching the pipeline, on every rebuild.
    orders = staged.sort_values(["order_id", "source_system"]).drop_duplicates("order_id")
    legacy = orders[
        (orders["source_system"] == "legacy_pos")
        & ~orders["is_test"]
        & (orders["status"] != "REFUNDED")
    ]
    # Night flag if UTC were wrongly read as local time.
    wrong_night = legacy["created_at_utc"].dt.hour < 4
    tests = pd.read_parquet(
        settings.processed_dir / "audit" / "test_audit.parquet"
    )
    return {
        "wrong_night": int((wrong_night != legacy["is_night"]).sum()),
        "test_orders": len(tests),
        "test_discount": float(tests["discount"].astype(float).sum()),
    }


def build_issue_log(settings: Settings) -> pd.DataFrame:
    """One row per issue: what was found, what was done and why it matters."""
    out = settings.quality_output_dir
    found = pd.read_csv(out / "issue_register.csv").set_index("check_id")
    steps = pd.read_csv(out / "reconciliation.csv").set_index("stage")
    impact = impact_numbers(settings)
    total = int(pd.read_csv(out / "reconciliation.csv")["rows_before"].iloc[0])

    def removal(check_id, stage, fix, effect):
        row = steps.loc[stage]
        return (check_id, int(row["rows_removed"]), fix,
                int(row["rows_before"]), int(row["rows_after"]), effect)

    def relabel(check_id, fix, effect):
        return (check_id, int(found.loc[check_id, "rows_affected"]), fix,
                total, total, effect)

    exact_gmv = steps.loc["Exact duplicate rows", "gmv_removed"]
    other_gmv = steps.loc["Other repeated order IDs", "gmv_removed"]
    refunded = -steps.loc["Refund rows moved to refund_amount", "gmv_removed"]

    entries = [
        removal("DQ01", "Exact duplicate rows", "Keep one copy",
                f"Signed GMV would be overstated by INR {exact_gmv:,.2f}"),
        removal("DQ02", "Other repeated order IDs",
                "Keep one row per order ID, preferring app",
                f"Signed GMV would be overstated by INR {other_gmv:,.2f}"),
        relabel("DQ04", "Map spellings to four cities",
                "City results would be split across spellings"),
        relabel("DQ05", "Read app as IST and legacy_pos as UTC",
                f"Reading UTC as local would mis-flag night for "
                f"{impact['wrong_night']:,} unique legacy orders"),
        removal("DQ11", "Test orders", "Exclude and keep an audit copy",
                f"{impact['test_orders']:,} fake orders carrying INR "
                f"{impact['test_discount']:,.2f} of discounts"),
        removal("DQ07", "Refund rows moved to refund_amount",
                "Attach to the original order",
                f"INR {refunded:,.2f} refunded; rows would inflate order counts"),
    ]
    log = pd.DataFrame(
        entries,
        columns=["check_id", "rows_affected", "fix", "rows_before",
                 "rows_after", "business_impact"],
    )
    log.insert(1, "issue", log["check_id"].map(found["issue"]))
    log.insert(2, "detection_rule", log["check_id"].map(found["detection_rule"]))
    log.to_csv(out / "issue_log.csv", index=False)
    return log


def markdown_table(frame: pd.DataFrame) -> str:
    """Turn a DataFrame into a Markdown table without extra dependencies."""
    lines = [
        "| " + " | ".join(frame.columns) + " |",
        "|" + "---|" * len(frame.columns),
    ]
    for row in frame.itertuples(index=False):
        lines.append("| " + " | ".join(str(value) for value in row) + " |")
    return "\n".join(lines)


DECISIONS = """
| Decision | Reason | Limitation |
|---|---|---|
| app is IST, legacy_pos is UTC | All cross-source pairs match only this way | Orders in one system are assumed to follow the same rule |
| One row per order ID, app preferred | Checked business values agree between duplicates | A conflict stops the pipeline for review |
| Refunds stay on the original order date | Keeps city, hour and group of the sale | Does not show the day cash was returned |
| Cancelled orders are kept and flagged | Metric treatment is decided per definition | Metrics must filter on is_delivered where needed |
| Night is 00:00 to before 04:00 IST | Assessment definition | None |
| Launch date is the first night order date | Matches the assignment date | Inferred from data, not from a launch document |
| No items table | Not supplied in the ZIP | No item-level analysis |
"""


def build_report(settings: Settings, target: Path) -> Path:
    """Assemble the report; every count comes from a saved output file."""
    out = settings.quality_output_dir
    log = build_issue_log(settings)
    register = pd.read_csv(out / "issue_register.csv")
    clean = register[register["result"] == "not found"]

    sections = [
        "# Data quality report",
        "Generated by `python -m src.pipeline`. Do not edit by hand.",
        "## Issues fixed",
        "Rows before and after refer to the stage where each fix is applied.",
        markdown_table(log),
        "## Row and GMV reconciliation",
        markdown_table(pd.read_csv(out / "reconciliation.csv").round(2)),
        "## Independent check (pandas against SQL)",
        markdown_table(pd.read_csv(out / "independent_check.csv")),
        "## Refunds",
        markdown_table(pd.read_csv(out / "refund_summary.csv").round(2)),
        "## Checks that found nothing",
        markdown_table(clean[["check_id", "issue", "detection_rule"]]),
        "## After normalising time and city",
        markdown_table(pd.read_csv(out / "post_normalisation_checks.csv")),
        "## Cleaning decisions and limitations",
        DECISIONS.strip(),
    ]
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text("\n\n".join(sections) + "\n", encoding="utf-8")
    return target
