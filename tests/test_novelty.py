import numpy as np
import pandas as pd
import pytest

from src.config import load_settings
from src.experimentation.novelty import (
    WEEKS,
    build_novelty,
    customer_week_panel,
    trend_test,
    verdict,
    weekly_figure,
)

REAL = load_settings()


def synthetic_panel(effect_by_week, seed=5, customers=600):
    """Control orders average 1.0 a week; treated add `effect_by_week[w]`."""
    rng = np.random.default_rng(seed)
    treated = rng.permutation([0, 1] * (customers // 2))
    rows = []
    for week in WEEKS:
        orders = 1.0 + effect_by_week(week) * treated + rng.normal(0, 0.5, customers)
        rows.append(pd.DataFrame({
            "customer_id": np.arange(customers), "treated": treated,
            "experiment_week": week, "night_orders": orders,
        }))
    return pd.concat(rows, ignore_index=True)


def test_fading_effect_is_detected():
    test = trend_test(synthetic_panel(lambda w: 0.9 - 0.1 * w), "night_orders")
    assert test["weekly_change"] == pytest.approx(-0.1, abs=0.03)
    assert test["weekly_change_p"] < 0.001
    assert verdict(test).startswith("fading")


def test_constant_effect_is_called_stable():
    test = trend_test(synthetic_panel(lambda w: 0.3), "night_orders")
    assert test["weekly_change_p"] > 0.05
    assert verdict(test).startswith("stable")


def test_a_growing_loss_is_called_growing_not_fading():
    test = trend_test(synthetic_panel(lambda w: -0.1 * w), "night_orders")
    assert test["average_effect"] < 0 and test["weekly_change"] < 0
    assert verdict(test).startswith("growing")


def test_panel_keeps_customers_without_orders_in_every_week():
    customers = pd.DataFrame({
        "customer_id": ["A", "B"], "city": ["X", "X"],
        "signup_date": ["2026-01-01"] * 2, "assigned_date": ["2026-09-28"] * 2,
        "experiment_group": ["control", "free_delivery"],
    })
    orders = pd.DataFrame({
        "order_id": ["1"], "customer_id": ["A"], "period": ["post_launch"],
        "is_delivered": [True], "is_night": [True], "gmv": [100], "delivery_fee": [25],
        "contribution_margin": [50.0], "experiment_week": [3],
    })
    panel = customer_week_panel(customers, orders)

    assert len(panel) == 2 * len(WEEKS)
    assert panel["night_orders"].sum() == 1
    assert panel.loc[(panel["customer_id"] == "A") & (panel["experiment_week"] == 3),
                     "night_orders"].iloc[0] == 1


def test_weekly_figure_has_one_point_per_week():
    table = pd.DataFrame({
        "week": WEEKS, "metric": "m", "abs_diff": np.linspace(1, 0, 8),
        "ci_low": np.linspace(0.5, -0.5, 8), "ci_high": np.linspace(1.5, 0.5, 8),
    })
    assert len(weekly_figure(table, "m").data[0].x) == 8


@pytest.mark.skipif(not (REAL.processed_dir / "fact_order_economics.parquet").exists(),
                    reason="pipeline outputs not available")
def test_real_novelty(tmp_path):
    result = build_novelty(REAL, tmp_path, tmp_path, n_boot=100)
    weekly = result["weekly"].set_index(["metric", "week"])
    trends = result["trends"].set_index("metric")
    orders = "Night orders per assigned customer"

    assert weekly.loc[(orders, 1), "rel_lift_pct"] > 25
    assert abs(weekly.loc[(orders, 8), "rel_lift_pct"]) < 5
    assert trends.loc[orders, "verdict"].startswith("fading")
    assert trends.loc[orders, "weekly_change_p"] < 0.001
    margin = "Night margin per assigned customer"
    assert trends.loc[margin, "verdict"].startswith("growing")
    assert weekly.loc[(margin, 8), "abs_diff"] < weekly.loc[(margin, 1), "abs_diff"] < 0
    assert (tmp_path / "weekly_night_orders_effect.html").exists()
