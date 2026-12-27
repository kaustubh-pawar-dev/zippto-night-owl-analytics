"""Unit Economics page."""
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from src.dashboard import city_band
from src.dashboard.executive import inr
from src.dashboard.metrics import GOODS_MARGIN, by_group, summarise

LINES = ["Margin on goods", "Delivery fee", "Rider cost", "Packaging", "Night store cost"]


def breakdown(cube: pd.DataFrame, night: pd.DataFrame) -> dict:
    """Per-order build-up of contribution margin (cost sheet formula). Costs are negative."""
    orders = cube["orders"].sum()
    if not orders:
        return {}
    totals = [GOODS_MARGIN * (cube["gmv"].sum() - cube["discount"].sum()),
              cube["delivery_fee"].sum(), -cube["rider_cost"].sum(),
              -cube["packaging_cost"].sum(), -night["allocated_store_cost"].sum()]
    return {name: float(value) / float(orders) for name, value in zip(LINES, totals)}


def render(cube: pd.DataFrame, night: pd.DataFrame) -> None:
    st.title("Unit Economics")
    st.caption("Per delivered order. Margin on goods is 22% of (GMV − discount). "
               "Refunds are shown separately as 'after refunds'.")
    segments = {label: (cube[cube["is_night"] == flag], night if flag else night.iloc[0:0])
                for label, flag in (("Night", True), ("Day", False))
                if (cube["is_night"] == flag).any()}

    rows = {}
    for label, (part, costs) in segments.items():
        totals = summarise(part, costs)
        rows[label] = {**breakdown(part, costs),
                       "Contribution margin": totals["cm_per_order"],
                       "After refunds": totals["cm_after_refunds_per_order"]}
    table = pd.DataFrame(rows)
    st.dataframe(table.map(lambda v: inr(v, 2)), width="stretch")

    for column, label in zip(st.columns(len(segments)), segments):
        values = [rows[label][name] for name in LINES]
        chart = go.Figure(go.Waterfall(
            x=LINES + ["Contribution margin"], y=values + [0],
            measure=["relative"] * len(LINES) + ["total"]))
        chart.update_layout(title=f"{label} order (₹)", showlegend=False)
        column.plotly_chart(chart, width="stretch")

    st.subheader("Drill down: city, then store")
    choice = st.radio("Orders", list(segments), horizontal=True)
    part, costs = segments[choice]
    city = st.selectbox("City", ["All cities"] + sorted(part["city"].unique()))
    level = "city"
    if city != "All cities":
        part, costs, level = part[part["city"] == city], costs[costs["city"] == city], "store_id"
    detail = by_group(part, costs, level).sort_values("cm_per_order")
    detail = detail[[level, "orders", "gmv", "store_cost", "cm", "cm_per_order",
                     "cm_after_refunds_per_order"]]
    detail.columns = ["City" if level == "city" else "Store", "Orders", "GMV (₹)",
                      "Store cost (₹)", "CM (₹)", "CM per order (₹)", "After refunds (₹)"]
    st.dataframe(detail.round(2), hide_index=True, width="stretch")
    st.download_button("Download this table (CSV)", detail.to_csv(index=False),
                       "unit_economics.csv", "text/csv")
    city_band.render(cube, night)
