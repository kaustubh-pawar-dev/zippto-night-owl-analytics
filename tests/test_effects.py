import numpy as np
import pandas as pd
import pytest

from src.config import load_settings
from src.experimentation.conversion import build_conversion
from src.experimentation.effects import (
    adjusted_effect,
    bootstrap_lift,
    customer_outcomes,
    estimate,
)

REAL = load_settings()


def frame_of(control, treated):
    return pd.DataFrame({
        "treated": [0] * len(control) + [1] * len(treated),
        "y": list(control) + list(treated),
    })


def test_binary_estimate_by_hand():
    frame = frame_of([1] * 10 + [0] * 90, [1] * 20 + [0] * 80)
    result = estimate(frame, "y", binary=True)

    assert result["abs_diff"] == pytest.approx(0.10)
    assert result["rel_lift_pct"] == pytest.approx(100.0)
    # pooled share 0.15 gives z = 0.10 / sqrt(0.15 * 0.85 * 0.02) = 1.980
    assert result["p_value"] == pytest.approx(0.0477, abs=0.0005)


def test_zero_control_mean_gives_no_relative_lift():
    result = estimate(frame_of([0] * 50, [1] * 5 + [0] * 45), "y", binary=True)
    assert np.isnan(result["rel_lift_pct"])


def test_customers_who_never_order_stay_in_the_denominator():
    customers = pd.DataFrame({
        "customer_id": ["A", "B", "C", "D"],
        "city": ["X"] * 4,
        "signup_date": ["2026-01-01"] * 4,
        "assigned_date": ["2026-09-28"] * 4,
        "experiment_group": ["control", "control", "free_delivery", "free_delivery"],
    })
    orders = pd.DataFrame({
        "order_id": ["1", "2", "3"],
        "customer_id": ["A", "C", "C"],
        "period": ["post_launch"] * 3,
        "is_delivered": [True] * 3,
        "is_night": [True, True, False],
        "gmv": [100, 100, 100],
        "delivery_fee": [25, 0, 15],
        "contribution_margin": [50.0, 40.0, 90.0],
    })
    result = customer_outcomes(customers, orders).set_index("customer_id")

    assert len(result) == 4
    assert result.loc["B", "all_orders"] == 0
    assert result["night_orders"].sum() == 2
    assert result.loc["C", "day_orders"] == 1


def test_bootstrap_is_reproducible_and_brackets_the_truth():
    rng = np.random.default_rng(3)
    frame = pd.DataFrame({"treated": rng.permutation([0, 1] * 2500)})
    frame["y"] = rng.poisson(1.0 + 0.2 * frame["treated"])  # true lift is 20%

    first = bootstrap_lift(frame, ["y"], seed=5, n=300)
    assert first.equals(bootstrap_lift(frame, ["y"], seed=5, n=300))
    assert first.loc["y", "lift_ci_low"] < 20 < first.loc["y", "lift_ci_high"]


def test_adjustment_removes_a_baseline_imbalance():
    rng = np.random.default_rng(11)
    size = 6000
    baseline = rng.poisson(3, size)
    # Heavier past buyers were more likely to get the treatment.
    treated = (rng.random(size) < 0.35 + 0.05 * baseline).astype(int)
    frame = pd.DataFrame({
        "treated": treated, "city": rng.choice(["A", "B"], size),
        "pre_orders": baseline, "pre_gmv": baseline * 500.0 + rng.normal(0, 80, size),
        "has_pre_order": (baseline > 0).astype(float),
        "tenure_days": rng.integers(60, 450, size),
    })
    frame["y"] = baseline + 0.5 * treated + rng.normal(0, 1, size)  # true effect 0.5

    naive = estimate(frame, "y", binary=False)["abs_diff"]
    adjusted = adjusted_effect(frame, "y")["adj_diff"]
    assert abs(adjusted - 0.5) < 0.1 < abs(naive - 0.5)


@pytest.mark.skipif(not (REAL.processed_dir / "fact_order_economics.parquet").exists(),
                    reason="pipeline outputs not available")
def test_real_conversion_and_frequency(tmp_path):
    table = build_conversion(REAL, tmp_path).set_index("metric")
    night = table.loc["Night orders per assigned customer"]

    assert (night["n_control"], night["n_treatment"]) == (20902, 21098)
    assert night["control_mean"] == pytest.approx(0.6501, abs=1e-4)   # matches Q12
    assert night["treatment_mean"] == pytest.approx(0.7467, abs=1e-4)
    assert night["p_value"] < 0.001
    assert night["lift_ci_low"] > 0
    assert table.loc["Night conversion (>=1 night order)", "p_value"] > 0.05
    assert table.loc["Purchase conversion (>=1 order, any time)", "p_value"] > 0.5
