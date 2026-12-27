"""Contribution margin by city and hour band, shown on Unit Economics."""
import pandas as pd
import streamlit as st

from src.dashboard.metrics import summarise

COLUMNS = ["city", "hour_band", "segment", "orders", "cm", "cm_per_order",
           "cm_after_refunds_per_order"]
LABELS = ["City", "Hour band (IST)", "Night or day", "Orders", "CM (\u20b9)",
          "CM per order (\u20b9)", "After refunds (\u20b9)"]


def city_band_table(cube: pd.DataFrame, night: pd.DataFrame) -> pd.DataFrame:
    """One row per city and hour band. All margins come from the shared summarise()."""
    rows = []
    for (city, band, is_night), part in cube.groupby(["city", "hour_band", "is_night"]):
        # Only night cells carry night store cost.
        costs = (night[(night["city"] == city) & (night["hour_band"] == band)]
                 if is_night else night.iloc[0:0])
        total = summarise(part, costs)
        rows.append({"city": city, "hour_band": band,
                     "segment": "Night" if is_night else "Day",
                     **{name: total[name] for name in COLUMNS[3:]}})
    return pd.DataFrame(rows, columns=COLUMNS)


def render(cube: pd.DataFrame, night: pd.DataFrame) -> None:
    st.subheader("Contribution margin by city and hour band")
    st.caption("Follows the sidebar filters. Night cells include their allocated night "
               "store cost; no store cost is given for day hours.")
    table = city_band_table(cube, night).round(2)
    table.columns = LABELS
    st.dataframe(table, hide_index=True, width="stretch")
    st.download_button("Download city and hour band margins (CSV)", table.to_csv(index=False),
                       "margin_by_city_hour_band.csv", "text/csv")
