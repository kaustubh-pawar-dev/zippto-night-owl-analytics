"""Executive Overview page."""
import pandas as pd
import plotly.express as px
import streamlit as st

from src.dashboard.metrics import by_group, night_vs_day, summarise


def inr(value: float | None, decimals: int = 0) -> str:
    """Rupees with Indian digit grouping."""
    if value is None or pd.isna(value):
        return "n/a"
    whole, _, fraction = f"{abs(value):.{decimals}f}".partition(".")
    if len(whole) > 3:
        head, tail = whole[:-3], whole[-3:]
        groups = []
        while head:
            groups.insert(0, head[-2:])
            head = head[:-2]
        whole = ",".join(groups + [tail])
    sign = "-" if value < 0 else ""
    return f"{sign}₹{whole}" + (f".{fraction}" if fraction else "")


def pct(value: float | None) -> str:
    return "n/a" if value is None or pd.isna(value) else f"{value:.2f}%"


def render(cube: pd.DataFrame, night: pd.DataFrame) -> None:
    st.title("Executive Overview")
    st.caption("Delivered orders. Contribution margin follows the cost sheet formula "
               "and includes night store cost.")
    total = summarise(cube, night)
    split = night_vs_day(cube, night)

    cards = [("Orders", f"{total['orders']:,}"), ("GMV", inr(total["gmv"])),
             ("Average order value", inr(total["aov"], 2)), ("Night share", pct(total["night_share_pct"])),
             ("Contribution margin", inr(total["cm"])), ("CM per order", inr(total["cm_per_order"], 2)),
             ("On-time", pct(total["on_time_pct"])), ("Refund rate", pct(total["refund_rate_pct"]))]
    for start in (0, 4):
        for column, (label, value) in zip(st.columns(4), cards[start:start + 4]):
            column.metric(label, value)

    night_row = split[split["segment"] == "Night"]
    if len(night_row):
        row = night_row.iloc[0]
        verb = "loses" if row["cm"] < 0 else "makes"
        st.info(f"In this selection a night order {verb} {inr(abs(row['cm_per_order']), 2)} on average "
                f"({inr(row['cm_after_refunds_per_order'], 2)} after refunds). "
                f"Night store cost is {inr(row['store_cost'])}.")

    st.subheader("Night against day")
    table = pd.DataFrame({
        "Segment": split["segment"],
        "Orders": split["orders"].map("{:,}".format),
        "AOV": split["aov"].map(lambda v: inr(v, 2)),
        "On-time": split["on_time_pct"].map(pct),
        "Refund rate": split["refund_rate_pct"].map(pct),
        "CM per order": split["cm_per_order"].map(lambda v: inr(v, 2)),
        "CM after refunds": split["cm_after_refunds_per_order"].map(lambda v: inr(v, 2)),
    })
    st.dataframe(table, hide_index=True, width="stretch")

    weekly = pd.concat(
        by_group(cube[cube["is_night"] == flag], night if flag else night.iloc[0:0], "week_start")
        .assign(segment=label)
        for label, flag in (("Night", True), ("Day", False)) if (cube["is_night"] == flag).any())
    st.subheader("Weekly contribution margin per order")
    trend = px.line(weekly, x="week_start", y="cm_per_order", color="segment", markers=True,
                    labels={"week_start": "Week starting", "cm_per_order": "CM per order (₹)",
                            "segment": ""})
    # Label the real Monday week starts; Plotly's automatic weekly ticks fall on Sundays.
    trend.update_xaxes(tickvals=sorted(weekly["week_start"].unique()), tickformat="%d %b")
    st.plotly_chart(trend, width="stretch")

    if len(night_row):
        cities = by_group(cube[cube["is_night"]], night, "city").sort_values("cm_per_order")
        st.subheader("Night contribution margin per order by city")
        st.plotly_chart(px.bar(cities, x="city", y="cm_per_order",
                               labels={"city": "City", "cm_per_order": "CM per order (₹)"}),
                        width="stretch")
    else:
        st.caption("There are no night orders in this selection, so night figures are not shown.")

    st.download_button("Download weekly figures (CSV)", weekly.to_csv(index=False),
                       "weekly_night_day.csv", "text/csv")
