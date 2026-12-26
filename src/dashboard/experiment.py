"""Experiment Intelligence page. Reads the validated experiment outputs."""
import json
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

OUTPUTS = Path(__file__).resolve().parents[2] / "outputs" / "experiments"
PRIMARY = "Night orders per assigned customer"


def read(name: str) -> pd.DataFrame:
    return pd.read_csv(OUTPUTS / f"{name}.csv")


def readable_p(table: pd.DataFrame, columns: list[str]) -> pd.DataFrame:
    """Show tiny p-values as "<0.0001" instead of long rows of zeros. Display only."""
    table = table.copy()
    for column in columns:
        table[column] = table[column].map(
            lambda p: "" if pd.isna(p) else "<0.0001" if p < 0.0001 else f"{p:.4f}")
    return table


def render() -> None:
    st.title("Experiment Intelligence")
    st.caption("Free night delivery against control, 28 Sep to 22 Nov 2026. These are full-experiment "
               "results over all assigned customers, including those with no orders, so the sidebar "
               "filters do not apply here.")
    try:
        results = read("experiment_results")
        weekly = read("weekly_effects")
        balance = read("balance")
        omnibus = read("balance_omnibus")
        design = json.loads((OUTPUTS / "design.json").read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        st.error(f"Could not load the experiment results: {error}")
        return

    main = results.set_index("metric").loc[PRIMARY]
    cards = [("Control, night orders per user", f"{main['control']:.3f}"),
             ("Free delivery", f"{main['treatment']:.3f}"),
             ("Lift", f"{main['rel_lift_pct']:.2f}%"),
             ("95% interval", f"{main['lift_ci_low']:.1f}% to {main['lift_ci_high']:.1f}%")]
    for column, (label, value) in zip(st.columns(4), cards):
        column.metric(label, value)
    sizes = design["sample_ratio"]
    st.write(f"Assigned customers: {sizes['control']:,} control and {sizes['free_delivery']:,} free "
             f"delivery. Sample ratio test p = {sizes['p_value']:.3f}.")

    series = weekly[weekly["metric"] == PRIMARY]
    last = series.sort_values("week").iloc[-1]
    st.warning("The average lift should not be projected forward: the effect fades over the eight "
               f"weeks and is {round(last['rel_lift_pct'], 1) + 0.0:.1f}% in week {int(last['week'])}.")
    st.subheader("Weekly effect (extra night orders per assigned customer)")
    chart = px.line(series.assign(up=series["ci_high"] - series["abs_diff"],
                                  down=series["abs_diff"] - series["ci_low"]),
                    x="week", y="abs_diff", error_y="up", error_y_minus="down", markers=True,
                    labels={"week": "Experiment week", "abs_diff": "Difference"})
    st.plotly_chart(chart, width="stretch")

    st.subheader("All outcome metrics")
    table = results[["metric", "control", "treatment", "rel_lift_pct", "lift_ci_low",
                     "lift_ci_high", "p_holm", "verdict"]]
    table.columns = ["Metric", "Control", "Free delivery", "Lift %", "Low %", "High %",
                     "Adjusted p", "Verdict"]
    st.dataframe(readable_p(table, ["Adjusted p"]), hide_index=True, width="stretch")
    st.caption("Margin figures here are after refunds and before night store cost.")
    st.download_button("Download results (CSV)", table.to_csv(index=False),
                       "experiment_results.csv", "text/csv")

    st.subheader("Were the groups alike before launch?")
    st.write(f"Joint balance test p = {omnibus['p_value'].iloc[0]:.4f}, so the groups were not "
             "perfectly alike. Check the standardised differences below: each is small. "
             "The adjusted estimate for pre-launch behaviour is in the robustness table.")
    st.dataframe(readable_p(balance, ["p_value", "p_holm"]), hide_index=True, width="stretch")
    st.subheader("Robustness checks")
    st.dataframe(readable_p(read("robustness"), ["p_value"]), hide_index=True, width="stretch")
