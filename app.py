"""Zippto Night Owl dashboard. Run: streamlit run app.py"""
import streamlit as st

from src.dashboard import executive
from src.dashboard.metrics import apply_filters, load_tables

st.set_page_config(page_title="Zippto Night Owl", page_icon="🌙", layout="wide")


@st.cache_data(show_spinner="Loading order data...")
def cached_tables():
    return load_tables()


try:
    cube, night = cached_tables()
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


def overview() -> None:
    selected = apply_filters(cube, filters)
    if selected.empty:
        st.warning("No delivered orders match these filters.")
        return
    executive.render(selected, apply_filters(night, filters))


st.navigation([st.Page(overview, title="Executive Overview", default=True)]).run()
