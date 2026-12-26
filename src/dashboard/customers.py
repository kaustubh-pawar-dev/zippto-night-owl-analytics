"""Customer Behaviour page."""
import pandas as pd
import plotly.express as px
import streamlit as st

from src.dashboard.metrics import DATA_DIR

BUCKETS = ["1", "2", "3", "4", "5 or more"]


def load_band(launch: pd.Timestamp) -> pd.DataFrame:
    """One row per pseudonymised customer, week and hour band (delivered orders only)."""
    band = pd.read_parquet(DATA_DIR / "dash_customer_band.parquet")
    band["week_start"] = pd.to_datetime(band["week_start"])
    band["period"] = (band["week_start"] >= launch).map({True: "post_launch", False: "pre_launch"})
    return band


def repeat_summary(band: pd.DataFrame) -> dict:
    """Night repeat rate (Q8): share of night customers with two or more night orders."""
    night = band[band["is_night"]].groupby("customer_key")["orders"].sum()
    return {"customers": band["customer_key"].nunique(), "night_customers": len(night),
            "repeaters": int((night >= 2).sum()),
            "repeat_pct": 100 * float((night >= 2).mean()) if len(night) else None,
            "night_counts": night}


def frequency_chart(table: pd.DataFrame):
    chart = px.bar(table, x="Night orders per customer", y="Customers")
    # A numeric axis would silently drop the text bucket "5 or more".
    chart.update_xaxes(type="category", categoryorder="array", categoryarray=BUCKETS)
    return chart


def render(band: pd.DataFrame) -> None:
    st.title("Customer Behaviour")
    st.caption("Customers with at least one delivered order in the selection. The repeat rate "
               "depends on the window: fewer weeks give customers less time to order again.")
    summary = repeat_summary(band)
    repeat = summary["repeat_pct"]
    cards = [("Active customers", f"{summary['customers']:,}"),
             ("Night customers", f"{summary['night_customers']:,}"),
             ("Night repeaters", f"{summary['repeaters']:,}"),
             ("Night repeat rate", "n/a" if repeat is None else f"{repeat:.2f}%")]
    for column, (label, value) in zip(st.columns(4), cards):
        column.metric(label, value)

    weekly = (band.groupby(["week_start", "is_night"])["customer_key"].nunique()
              .reset_index(name="customers"))
    weekly["segment"] = weekly.pop("is_night").map({True: "Night", False: "Day"})
    st.subheader("Active customers each week")
    chart = px.line(weekly, x="week_start", y="customers", color="segment", markers=True,
                    labels={"week_start": "Week starting", "customers": "Customers", "segment": ""})
    chart.update_xaxes(tickvals=sorted(weekly["week_start"].unique()), tickformat="%d %b")
    st.plotly_chart(chart, width="stretch")

    counts = summary["night_counts"]
    if len(counts):
        spread = (counts.clip(upper=5).value_counts().reindex(range(1, 6), fill_value=0))
        table = pd.DataFrame({"Night orders per customer": BUCKETS, "Customers": spread.values})
        st.subheader("How often night customers order")
        st.plotly_chart(frequency_chart(table), width="stretch")
        st.download_button("Download this distribution (CSV)", table.to_csv(index=False),
                           "night_frequency.csv", "text/csv")
