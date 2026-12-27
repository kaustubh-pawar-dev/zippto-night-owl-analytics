"""Zippto Night Owl dashboard. Run: streamlit run app.py"""
from collections.abc import Callable

import streamlit as st

from src.dashboard import (ask, customers, daytime, decision, delivery, economics, executive,
                           experiment, forecast, quality, questions)
from src.dashboard.metrics import apply_filters, load_tables

st.set_page_config(page_title="Zippto Night Owl", page_icon="🌙", layout="wide")


@st.cache_data(show_spinner="Loading order data...")
def cached_tables():
    cube, night = load_tables()
    launch = cube.loc[cube["period"] == "post_launch", "order_date"].min()
    return cube, night, customers.load_band(launch)


try:
    cube, night, band = cached_tables()
except (OSError, KeyError, ValueError) as error:
    st.error(f"Could not load the dashboard data: {error}")
    st.stop()

PERIODS = {"Since launch": ["post_launch"], "Before launch": ["pre_launch"], "All 16 weeks": []}
GROUPS = {"control": "Control", "free_delivery": "Free delivery"}

with st.sidebar:
    st.header("Filters")
    period = st.radio("Period", list(PERIODS))
    st.caption("Leave a box empty to include everything.")
    in_period = apply_filters(cube, {"period": PERIODS[period]})
    filters = {
        "period": PERIODS[period],
        "city": st.multiselect("City", sorted(cube["city"].unique())),
        "hour_band": st.multiselect("Hour band", sorted(cube["hour_band"].unique())),
        "week_start": st.multiselect("Week starting", sorted(in_period["week_start"].unique()),
                                     format_func=lambda d: d.strftime("%d %b %Y")),
        "experiment_group": st.multiselect("Experiment group", list(GROUPS), format_func=GROUPS.get),
    }


def filtered(render: Callable) -> None:
    selected = apply_filters(cube, filters)
    if selected.empty:
        st.warning("No delivered orders match these filters.")
        return
    render(selected, apply_filters(night, filters))


def customer_behaviour() -> None:
    selected = apply_filters(band, filters)
    if selected.empty:
        st.warning("No delivered orders match these filters.")
        return
    customers.render(selected)


def daytime_habit() -> None:
    daytime.render(tuple(filters["city"]), tuple(filters["experiment_group"]))


def night_demand_forecast() -> None:
    forecast.render(tuple(filters["city"]))


def delivery_operations() -> None:
    filtered(delivery.render)


def cfo_decision() -> None:
    decision.render(cube, night)


def overview() -> None:
    filtered(executive.render)


def unit_economics() -> None:
    filtered(economics.render)


st.navigation([
    st.Page(overview, title="Executive Overview", default=True),
    st.Page(unit_economics, title="Unit Economics"),
    st.Page(experiment.render, title="Experiment Intelligence", url_path="experiment"),
    st.Page(customer_behaviour, title="Customer Behaviour"),
    st.Page(daytime_habit, title="Daytime Habit Analysis"),
    st.Page(night_demand_forecast, title="Night Demand Forecast"),
    st.Page(delivery_operations, title="Delivery Operations"),
    st.Page(quality.render, title="Data Quality", url_path="data_quality"),
    st.Page(questions.render, title="Business Questions", url_path="questions"),
    st.Page(cfo_decision, title="CFO Decision Centre"),
    st.Page(ask.render, title="Ask the Data", url_path="ask"),
]).run()
