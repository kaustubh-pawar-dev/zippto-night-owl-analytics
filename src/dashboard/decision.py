"""CFO Decision Centre: recommendation, scenarios and limits."""
from pathlib import Path

import pandas as pd
import streamlit as st

from src.dashboard.executive import inr
from src.dashboard.metrics import GOODS_MARGIN, apply_filters, by_group, summarise

OUTPUTS = Path(__file__).resolve().parents[2] / "outputs"
WEAK_CITIES = ["Gurugram", "Hyderabad"]


def scenarios(cube: pd.DataFrame, night: pd.DataFrame) -> dict:
    """Night contribution margin since launch (cost sheet formula) under each choice."""
    cube, night = (apply_filters(t, {"period": ["post_launch"]}) for t in (cube, night))
    cube = cube[cube["is_night"]]
    weak = cube["city"].isin(WEAK_CITIES)
    current = summarise(cube, night)["cm"]
    kept = summarise(cube[~weak], night[~night["city"].isin(WEAK_CITIES)])["cm"]
    return {"Keep as it is": current, "Close night service in Gurugram and Hyderabad": kept,
            "Stop night service everywhere": 0.0}


def fee_gain(cube: pd.DataFrame) -> float:
    """Estimated gain over 8 weeks if every assigned customer had paid the night fee.

    Assumes everyone behaves like the control group. Margin is after refunds."""
    results = pd.read_csv(OUTPUTS / "experiments" / "experiment_results.csv").set_index("metric")
    row = results.loc["Night margin per assigned customer"]
    return float((row["control"] - row["treatment"]) * row["n_treatment"])


def render(cube: pd.DataFrame, night: pd.DataFrame) -> None:
    st.title("CFO Decision Centre")
    st.caption("Since launch, all cities and both groups. The sidebar filters do not apply here.")
    totals = scenarios(cube, night)
    current = totals["Keep as it is"]
    post = apply_filters(cube, {"period": ["post_launch"]})
    nights = apply_filters(night, {"period": ["post_launch"]})
    stores = by_group(post[post["is_night"]], nights, "store_id")
    st.error(f"Night delivery lost {inr(-current)} in the 8 weeks since launch. "
             "Recommendation: change it, do not keep it as it is.")
    st.markdown(f"""
1. **Charge the night delivery fee again.** Free delivery raised night orders, but lowered total
   margin per customer, and its order lift had faded by week 8.
2. **Close night service in Gurugram and Hyderabad.** These stores are far below break-even volume.
3. **Keep Mumbai and Bengaluru on an 8-week review.** Continue only if they reach break-even.
4. **Close in stages and watch daytime orders**, because the effect of closing is not yet measured.
""")
    st.subheader("Night contribution margin by choice (8 weeks)")
    table = pd.DataFrame({"Choice": list(totals), "Night margin": [inr(v) for v in totals.values()],
                          "Change against today": [inr(v - current) for v in totals.values()]})
    st.dataframe(table, hide_index=True, width="stretch")
    st.caption("Closure choices assume the closed stores' night orders are lost entirely, with no "
               "change to daytime orders. They do not include the fee change.")
    st.write(f"Charging the fee to everyone would have added about {inr(fee_gain(post))} over the "
             "same 8 weeks (after refunds, assuming all customers behave like the control group). "
             "This estimate is separate from the table and should not simply be added to it.")

    st.subheader("Why not stop everywhere?")
    st.write("On current numbers, stopping everywhere saves more than closing two cities. Keeping "
             "Mumbai and Bengaluru is a judgement that the fee can close their smaller gap. "
             "If the review shows it has not, stop them too.")
    st.subheader("Night stores, weakest first")
    view = stores[["store_id", "orders", "cm", "cm_per_order"]].sort_values("cm")
    view.columns = ["Store", "Night orders", "Margin (₹)", "Per order (₹)"]
    st.dataframe(view.round(2), hide_index=True, width="stretch")
    break_even = pd.read_csv(OUTPUTS / "economics" / "profit_break_even.csv").iloc[0]
    st.write(f"Break-even needs about {break_even['break_even_orders_per_store_night']:.0f} night "
             f"orders per store per night once refunded margin is also deducted; the average is {break_even['orders_per_store_night']:.0f}.")
    st.subheader("What could make this wrong")
    st.markdown(f"""
- Night service may bring daytime orders. The experiment compares free with paid delivery,
  not service with no service, so it cannot settle this.
- The margin on goods ({GOODS_MARGIN:.0%}), rider cost and store cost come from one cost sheet.
  Deducting refunded margin makes the night loss larger.
- Eight weeks may be too short for night demand to mature.
""")
