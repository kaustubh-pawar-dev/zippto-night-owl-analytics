import numpy as np
import pandas as pd
import pytest

from src.config import load_settings
from src.economics.model import CostModel
from src.experimentation.robustness import (
    build_robustness,
    cancelled_order_cost,
    relative_lift,
    winsorise,
    with_margin_change,
)

REAL = load_settings()
MODEL = CostModel(0.22, 7.0, 2300.0, {1: 58.0, 12: 34.0}, "margin_on_refunded_goods", False)


def test_relative_lift_is_undefined_for_a_non_positive_baseline():
    assert relative_lift(5.0, 50.0) == pytest.approx(10.0)
    assert np.isnan(relative_lift(-3.0, -10.0))
    assert np.isnan(relative_lift(3.0, 0.0))


def test_refund_rules_restate_margin_by_hand():
    orders = pd.DataFrame({"contribution_margin": [59.0], "refund_amount": [100.0]})
    # Ignoring refunds returns the 22% margin on the refunded goods: 59 + 22 = 81.
    assert with_margin_change(orders, 0.22)["contribution_margin"].iloc[0] == pytest.approx(81.0)
    # Deducting the full cash refund: 59 + 22 - 100 = -19.
    assert with_margin_change(orders, 0.22 - 1)["contribution_margin"].iloc[0] == pytest.approx(-19.0)


def test_cancelled_orders_cost_rider_plus_packaging_and_ignore_delivered_ones():
    orders = pd.DataFrame({
        "customer_id": ["A", "A", "B"], "period": ["post_launch"] * 3,
        "is_delivered": [False, False, True], "order_hour": [1, 12, 1],
        "is_night": [True, False, True],
    })
    cost = cancelled_order_cost(None, orders, MODEL)
    assert cost.loc["A", "cost"] == pytest.approx((58 + 7) + (34 + 7))
    assert cost.loc["A", "night_cost"] == pytest.approx(58 + 7)
    assert "B" not in cost.index


def test_winsorising_caps_only_the_extreme_customers():
    frame = pd.DataFrame({"y": [1.0] * 99 + [1000.0]})
    capped = winsorise(frame, ["y"], 0.99)
    assert capped["y"].max() < 15 and capped["y"].iloc[0] == 1.0


@pytest.mark.skipif(not (REAL.processed_dir / "fact_order_economics.parquet").exists(),
                    reason="pipeline outputs not available")
def test_real_robustness(tmp_path):
    table = build_robustness(REAL, tmp_path)
    key = table.set_index(["scenario", "metric"])

    base = key.loc[("Base case", "All margin per assigned customer")]
    assert base["abs_diff"] == pytest.approx(-7.7527, abs=1e-3)       # matches Step 23
    margins = table[table["metric"].str.contains("margin")]
    assert (margins["abs_diff"] < 0).all()                            # same direction everywhere
    night = table[table["metric"] == "Night margin per assigned customer"]
    assert (night["p_value"] < 0.05).all()
    assert key.loc[("Weeks 5-8", "Night orders per assigned customer"), "abs_diff"] < \
        key.loc[("Weeks 1-4", "Night orders per assigned customer"), "abs_diff"]
    wrong_clock = key.loc[("Wrong timezone: raw timestamps read as local",
                           "Night orders per assigned customer"), "abs_diff"]
    assert wrong_clock < key.loc[("Base case", "Night orders per assigned customer"), "abs_diff"]
    assert key.loc[("Cancelled orders carry rider and packaging cost",
                    "All margin per assigned customer"), "abs_diff"] < base["abs_diff"]
    assert (tmp_path / "clustering_check.csv").exists()
