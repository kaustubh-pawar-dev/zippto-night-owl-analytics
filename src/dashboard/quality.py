"""Data Quality page. Reads the cleaning audit outputs."""
import json
from pathlib import Path

import pandas as pd
import streamlit as st

OUTPUTS = Path(__file__).resolve().parents[2] / "outputs"
SECTIONS = [
    ("Row and GMV reconciliation", "reconciliation"),
    ("Issues found and fixes applied", "issue_log"),
    ("Every check run, including those that found nothing", "issue_register"),
    ("How the timezone rule was established", "timezone_evidence"),
    ("City spelling map", "city_mapping"),
    ("SQL pipeline against a separate pandas check", "independent_check"),
]


def render() -> None:
    st.title("Data Quality")
    st.caption("Audit of the full 16-week dataset. The sidebar filters do not apply here.")
    try:
        answers = json.loads((OUTPUTS / "business_answers" / "headline_answers.json")
                             .read_text(encoding="utf-8"))
        tables = {name: pd.read_csv(OUTPUTS / "data_quality" / f"{name}.csv")
                  for _, name in SECTIONS}
    except (OSError, ValueError) as error:
        st.error(f"Could not load the data quality outputs: {error}")
        return

    flow = tables["reconciliation"]
    cards = [("Raw rows", f"{int(flow['rows_before'].iloc[0]):,}"),
             ("Clean orders", f"{int(flow['rows_after'].iloc[-1]):,}"),
             ("Duplicate rows removed", f"{answers['Q10 duplicate rows removed']:,}"),
             ("Raw rows in UTC", f"{answers['Q11 UTC raw rows']:,}")]
    for column, (label, value) in zip(st.columns(4), cards):
        column.metric(label, value)
    st.caption("Clean orders include every status; the other pages count delivered orders.")

    for title, name in SECTIONS:
        st.subheader(title)
        st.dataframe(tables[name], hide_index=True, width="stretch")
    st.download_button("Download issue log (CSV)", tables["issue_log"].to_csv(index=False),
                       "issue_log.csv", "text/csv")
