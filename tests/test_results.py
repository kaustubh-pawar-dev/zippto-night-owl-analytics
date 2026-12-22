import numpy as np
import pandas as pd
import pytest

from src.config import load_settings
from src.experimentation.results import PRIMARY, build_results, holm, readout

REAL = load_settings()


def test_holm_by_hand():
    adjusted = holm(pd.Series([0.01, 0.04, 0.03, 0.02]))
    # Sorted p: 0.01, 0.02, 0.03, 0.04 -> x4, x3, x2, x1, kept non-decreasing.
    assert adjusted.round(4).tolist() == [0.04, 0.06, 0.06, 0.06]


def test_holm_leaves_missing_values_alone():
    adjusted = holm(pd.Series([0.01, np.nan, 0.5]))
    assert np.isnan(adjusted.iloc[1])
    assert adjusted.iloc[0] == pytest.approx(0.02)


def row(metric, diff, lift, p, n=1000):
    return {"metric": metric, "n_control": n, "n_treatment": n, "control": 10.0,
            "treatment": 10.0 + diff, "abs_diff": diff, "ci_low": diff - 1, "ci_high": diff + 1,
            "rel_lift_pct": lift, "lift_ci_low": lift - 1, "lift_ci_high": lift + 1, "p_value": p}


def test_readout_separates_families_and_judges_materiality():
    table = readout(pd.DataFrame([
        row("Night orders per assigned customer", 1.5, 15.0, 0.001),    # primary, real and big
        row("All margin per assigned customer", -0.1, -1.0, 0.001),     # primary, real but small
        row("Night conversion (>=1 night order)", 0.1, 1.0, 0.20),      # primary, noise
        row("Day orders per assigned customer", 0.5, 5.0, 0.03),        # exploratory
        row("Night GMV per assigned customer", 2.0, 20.0, 0.04),        # exploratory
    ])).set_index("metric")

    assert table.loc["Night orders per assigned customer", "family"] == "primary"
    assert table.loc["Day orders per assigned customer", "family"] == "exploratory"
    assert table.loc["Night orders per assigned customer", "verdict"] == "higher (material)"
    assert table.loc["All margin per assigned customer", "verdict"] == "lower (small)"
    assert table.loc["Night conversion (>=1 night order)", "verdict"] == "no detectable difference"
    # Two exploratory p-values of 0.03 and 0.04 are corrected together: 0.06 and 0.06.
    assert not table.loc["Day orders per assigned customer", "significant"]
    # Money effects are scaled to the whole free-delivery group.
    assert table.loc["All margin per assigned customer", "total_effect_inr"] == pytest.approx(-100.0)
    assert np.isnan(table.loc["Night conversion (>=1 night order)", "total_effect_inr"])


@pytest.mark.skipif(not (REAL.processed_dir / "fact_order_economics.parquet").exists(),
                    reason="pipeline outputs not available")
def test_real_readout(tmp_path):
    table = build_results(REAL, tmp_path).set_index("metric")

    assert set(table.index[table["family"] == "primary"]) == set(PRIMARY)
    assert table.loc["Night orders per assigned customer", "verdict"] == "higher (material)"
    assert table.loc["Night conversion (>=1 night order)", "verdict"] == "no detectable difference"
    assert table.loc["AOV, night orders", "verdict"] == "no detectable difference"
    margin = table.loc["All margin per assigned customer"]
    assert margin["significant"] and margin["p_holm"] > margin["p_value"]
    assert margin["total_effect_ci_high"] < 0
    assert (tmp_path / "experiment_results.csv").exists()
