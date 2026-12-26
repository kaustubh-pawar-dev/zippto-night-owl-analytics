"""Delivery Operations page."""
import pandas as pd
import plotly.express as px
import streamlit as st


def on_time(cube: pd.DataFrame, keys: list[str]) -> pd.DataFrame:
    table = cube.groupby(keys)[["orders", "on_time_orders", "timed_orders"]].sum().reset_index()
    table["on_time_pct"] = 100 * table["on_time_orders"] / table["timed_orders"]
    return table


def render(cube: pd.DataFrame, night: pd.DataFrame) -> None:
    st.title("Delivery Operations")
    st.caption("On-time means delivered minutes did not exceed promised minutes.")
    if len(night):
        late = night["delivered_minutes"] > night["promised_minutes"]
        cards = [("Night orders", f"{len(night):,}"),
                 ("Average delivery minutes", f"{night['delivered_minutes'].mean():.1f}"),
                 ("Average promised minutes", f"{night['promised_minutes'].mean():.1f}"),
                 ("Night orders delivered late", f"{100 * late.mean():.2f}%")]
        for column, (label, value) in zip(st.columns(4), cards):
            column.metric(label, value)

    st.subheader("On-time % by hour of day (IST)")
    hours = on_time(cube, ["order_hour"])
    st.plotly_chart(px.bar(hours, x="order_hour", y="on_time_pct",
                           labels={"order_hour": "Order hour", "on_time_pct": "On-time %"}),
                    width="stretch")

    st.subheader("Store detail")
    stores = on_time(cube, ["city", "store_id", "is_night"])
    stores["segment"] = stores.pop("is_night").map({True: "Night", False: "Day"})
    stores = stores[["city", "store_id", "segment", "orders", "on_time_pct"]]
    stores.columns = ["City", "Store", "Segment", "Orders", "On-time %"]
    stores = stores.sort_values("On-time %")
    st.dataframe(stores.round(2), hide_index=True, width="stretch")
    st.download_button("Download store detail (CSV)", stores.to_csv(index=False),
                       "store_on_time.csv", "text/csv")

    if len(night):
        st.subheader("Night delivery time")
        st.plotly_chart(px.histogram(night, x="delivered_minutes", nbins=40,
                                     labels={"delivered_minutes": "Delivered minutes"}),
                        width="stretch")
