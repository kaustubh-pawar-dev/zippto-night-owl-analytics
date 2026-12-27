"""Daytime Habit Analysis page. Reads the grouped totals, with no customer data."""
import pandas as pd
import plotly.express as px
import streamlit as st

from src.analytics import daytime_habit as dh
from src.dashboard.executive import inr

# metric: (label, formatter)
CHARTS = {
    "orders_per_customer": ("Daytime orders per customer", lambda v: f"{v:.2f}"),
    "gmv_per_customer": ("Daytime GMV per customer", lambda v: inr(v, 2)),
    "cm_per_customer": ("Daytime contribution margin per customer", lambda v: inr(v, 2)),
    "repeat_rate_pct": ("Daytime repeat rate (2+ orders)", lambda v: f"{v:.2f}%"),
}
TABLE = {
    "orders": ("Daytime orders", lambda v: f"{v:,.0f}"),
    "orders_per_customer": CHARTS["orders_per_customer"],
    "gmv": ("Daytime GMV", inr),
    "gmv_per_customer": CHARTS["gmv_per_customer"],
    "gmv_per_order": ("Daytime GMV per order", lambda v: inr(v, 2)),
    "cm": ("Daytime contribution margin", inr),
    "cm_per_customer": CHARTS["cm_per_customer"],
    "cm_per_order": ("Contribution margin per daytime order", lambda v: inr(v, 2)),
    "cm_after_refunds": ("Contribution margin after refunds", inr),
    "active_rate_pct": ("Customers with a daytime order", lambda v: f"{v:.2f}%"),
    "repeat_rate_pct": CHARTS["repeat_rate_pct"],
}
WARNING = ("This is an observational comparison, not an experiment. Night customers chose to "
           "order at night, so any difference is an association and not proof that night "
           "delivery caused it. No significance test was run.")


def show(value: float, formatter) -> str:
    return "n/a" if pd.isna(value) else formatter(value)


def comparison(changed: pd.DataFrame) -> pd.DataFrame:
    """Formatted before/after table. Rates change in points, everything else also in %."""
    rows = []
    for row in changed.itertuples():
        label, formatter = TABLE[row.metric]
        rate = row.metric.endswith("_pct")
        change = show(row.change, formatter)
        if rate and not pd.isna(row.change):
            change = f"{row.change:+.2f} points"
        rows.append({"Measure": label, "Group": row.cohort,
                     "Before launch": show(row.before, formatter),
                     "After launch": show(row.after, formatter), "Change": change,
                     "Change %": "n/a" if pd.isna(row.change_pct) else f"{row.change_pct:+.2f}%"})
    return pd.DataFrame(rows)


def interpretation(changed: pd.DataFrame) -> list[str]:
    """One sentence per headline measure, comparing the two groups' percentage changes."""
    indexed = changed.set_index(["metric", "cohort"])["change_pct"]
    lines = []
    for metric, (label, _) in CHARTS.items():
        night, never = (indexed.get((metric, c)) for c in dh.COHORTS)
        if pd.isna(night) or pd.isna(never):
            lines.append(f"{label}: no percentage comparison is possible for this selection.")
            continue
        lines.append(f"{label}: night customers {night:+.2f}%, never-night customers "
                     f"{never:+.2f}%, a gap of {night - never:+.2f} percentage points.")
    return lines


def render(cities: tuple = (), groups: tuple = ()) -> None:
    st.title("Daytime Habit Analysis")
    st.write("Did customers who started ordering at night change their daytime behaviour, "
             "compared with customers who never ordered at night?")
    st.warning(WARNING)
    st.markdown(
        "- **Night customers:** at least one delivered order from 00:00 to 04:00 IST between "
        "28 Sep and 22 Nov 2026.\n"
        "- **Never-night customers:** every other eligible customer, including those with no "
        "orders.\n"
        "- **Periods:** eight weeks before launch (3 Aug to 27 Sep) and eight weeks after "
        "(28 Sep to 22 Nov).\n"
        "- **Measures:** delivered daytime orders only. Per-customer figures and rates divide "
        "by every customer in the group.")
    st.caption("City and experiment group filters apply. Period, hour band and week filters "
               "do not, because they would break the comparison.")
    try:
        summary = pd.read_csv(dh.OUTPUT_PATH)
    except (OSError, ValueError) as error:
        st.error(f"Could not load the daytime habit summary: {error}")
        return

    view = st.radio("Customers included", list(dh.VIEWS), horizontal=True)
    if view == dh.BASELINE:
        st.info("Both groups are limited to customers with a daytime order before launch. "
                "Selecting on the earlier period makes a fall afterwards likely for both, so "
                "compare the groups with each other, not before with after.")
    else:
        st.info("Night customers were all active after launch by definition, while the "
                "never-night group includes people who stopped ordering or never ordered.")
    table = dh.add_ratios(summary, cities, groups)
    table = table[(table["view"] == view) & (table["customers"] > 0)]
    if table.empty:
        st.warning("No customers match these filters.")
        return
    changed = dh.changes(table.assign(view=view), view)

    sizes = table[table["period"] == dh.PERIODS[1]].set_index("cohort")["customers"]
    orders = changed.set_index(["metric", "cohort"]).loc["orders_per_customer"]
    cards = st.columns(4)
    for column, cohort in zip(cards[:2], dh.COHORTS):
        column.metric(cohort, f"{int(sizes.get(cohort, 0)):,}")
    for column, cohort in zip(cards[2:], dh.COHORTS):
        value = orders["change_pct"].get(cohort)
        column.metric(f"Orders per customer: {cohort.split()[0].lower()}",
                      "n/a" if pd.isna(value) else f"{value:+.2f}%")

    st.subheader("What changed")
    st.markdown("\n".join(f"- {line}" for line in interpretation(changed)))

    st.subheader("Before and after")
    for index, (metric, (label, _)) in enumerate(CHARTS.items()):
        if index % 2 == 0:
            columns = st.columns(2)
        chart = px.bar(table, x="cohort", y=metric, color="period", barmode="group",
                       category_orders={"period": list(dh.PERIODS),
                                        "cohort": list(dh.COHORTS)},
                       labels={"cohort": "", "period": "", metric: ""}, title=label)
        chart.update_yaxes(rangemode="tozero")
        columns[index % 2].plotly_chart(chart, width="stretch")

    st.subheader("Full comparison")
    shown = comparison(changed)
    st.dataframe(shown, hide_index=True, width="stretch")
    st.caption("Margin follows the cost sheet formula; daytime orders carry no store cost.")
    st.subheader("Customer counts")
    counts = table[["cohort", "period", "customers", "active_customers", "repeat_customers"]]
    counts.columns = ["Group", "Period", "All customers", "With a daytime order",
                      "With two or more"]
    st.dataframe(counts, hide_index=True, width="stretch")
    st.download_button("Download comparison (CSV)", shown.to_csv(index=False),
                       "daytime_habit.csv", "text/csv")
