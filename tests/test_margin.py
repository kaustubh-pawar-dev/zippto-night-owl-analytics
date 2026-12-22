import numpy as np
import pandas as pd
import pytest

from src.config import load_settings
from src.experimentation.margin import (
    build_margin,
    margin_decomposition,
    ratio_effects,
)

REAL = load_settings()


def customers(rows):
    """rows: (treated, orders, gmv, cm, fee) per customer."""
    return pd.DataFrame(
        rows, columns=["treated", "night_orders", "night_gmv", "night_cm", "night_fee"]
    )


def test_ratio_is_total_over_total_not_average_of_averages():
    frame = customers([
        (0, 1, 10.0, 1.0, 25.0), (0, 3, 30.0, 3.0, 75.0),   # control: 40 / 4 = 10
        (1, 1, 20.0, 2.0, 0.0), (1, 1, 20.0, 2.0, 0.0),     # treated: 40 / 2 = 20
    ])
    result = ratio_effects(frame, {"AOV": ("night_gmv", "night_orders")}, seed=1, n=200)

    assert result.loc[0, "control"] == pytest.approx(10.0)
    assert result.loc[0, "treatment"] == pytest.approx(20.0)
    assert result.loc[0, "abs_diff"] == pytest.approx(10.0)


def test_zero_denominator_gives_no_ratio():
    frame = customers([(0, 0, 0.0, 0.0, 0.0)] * 3 + [(1, 1, 10.0, 1.0, 0.0)] * 3)
    result = ratio_effects(frame, {"AOV": ("night_gmv", "night_orders")}, seed=1, n=50)
    assert np.isnan(result.loc[0, "control"])
    assert np.isnan(result.loc[0, "p_value"])


def test_ratio_effects_are_reproducible():
    rng = np.random.default_rng(2)
    orders = rng.poisson(1, 400)
    frame = pd.DataFrame({
        "treated": [0, 1] * 200, "night_orders": orders,
        "night_gmv": orders * 100.0, "night_cm": orders * 40.0, "night_fee": orders * 25.0,
    })
    metrics = {"AOV": ("night_gmv", "night_orders")}
    assert ratio_effects(frame, metrics, 9, 100).equals(ratio_effects(frame, metrics, 9, 100))


def test_decomposition_by_hand():
    frame = customers([
        (0, 1, 100.0, 60.0, 25.0), (0, 0, 0.0, 0.0, 0.0),   # control: 0.5 orders, 60 per order
        (1, 1, 100.0, 35.0, 0.0), (1, 1, 100.0, 35.0, 0.0),  # treated: 1.0 orders, 35 per order
    ])
    result = margin_decomposition(frame).set_index("measure")

    assert result.loc["night_margin_per_customer", "control"] == pytest.approx(30.0)
    assert result.loc["night_margin_per_customer", "free_delivery"] == pytest.approx(35.0)
    # Margin per order must rise by 60 / 35 - 1 = 71.4% in orders to break even.
    assert result.loc["order_lift_needed_to_break_even_pct", "control"] == pytest.approx(71.43, abs=0.01)
    assert result.loc["order_lift_needed_to_break_even_pct", "free_delivery"] == pytest.approx(100.0)


@pytest.mark.skipif(not (REAL.processed_dir / "fact_order_economics.parquet").exists(),
                    reason="pipeline outputs not available")
def test_real_margin_effects(tmp_path):
    tables = build_margin(REAL, tmp_path)
    ratio = tables["margin_ratio"].set_index("metric")
    customer = tables["margin_customer"].set_index("metric")
    night_margin = customer.loc["Night margin per assigned customer"]

    assert ratio.loc["AOV, night orders", "p_value"] > 0.05
    assert ratio.loc["Margin per night order", "abs_diff"] == pytest.approx(-24.70, abs=0.01)
    assert ratio.loc["Fee revenue per night order", "p_value"] == 0.0
    assert night_margin["ci_high"] < 0 < night_margin["control_mean"]
    assert customer.loc["All margin per assigned customer", "p_value"] < 0.05
