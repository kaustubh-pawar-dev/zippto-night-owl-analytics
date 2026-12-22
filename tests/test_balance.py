import numpy as np
import pandas as pd
import pytest

from src.config import load_settings
from src.experimentation.balance import (
    build_balance,
    omnibus_test,
    permutation_check,
    standardised_difference,
)

REAL = load_settings()


def test_standardised_difference_by_hand():
    control = pd.Series([1.0, 3.0])  # mean 2, variance 2
    treated = pd.Series([2.0, 4.0])  # mean 3, variance 2
    assert standardised_difference(control, treated) == pytest.approx(1 / np.sqrt(2))


def synthetic(shift: float) -> pd.DataFrame:
    """2,000 customers; `shift` makes treated customers heavier buyers."""
    rng = np.random.default_rng(7)
    treated = rng.permutation([0, 1] * 1000)
    orders = rng.poisson(3 + shift * treated)
    return pd.DataFrame({
        "treated": treated,
        "city": rng.choice(["A", "B", "C"], 2000),
        "pre_orders": orders,
        "pre_gmv": orders * 500.0 + rng.normal(0, 50, 2000),
        "pre_cm": orders * 90.0 + rng.normal(0, 20, 2000),
        "tenure_days": rng.integers(50, 450, 2000),
        "has_pre_order": (orders > 0).astype(float),
    })


def test_omnibus_test_is_calm_for_random_labels_and_loud_for_imbalance():
    assert omnibus_test(synthetic(0.0))["p_value"] > 0.01
    assert omnibus_test(synthetic(1.0))["p_value"] < 0.001


def test_permutation_check_is_reproducible_and_detects_imbalance():
    frame = synthetic(1.0)
    first = permutation_check(frame, seed=1, n=50)
    assert first == permutation_check(frame, seed=1, n=50)
    assert first < 0.05


@pytest.mark.skipif(not (REAL.processed_dir / "fact_order_economics.parquet").exists(),
                    reason="pipeline outputs not available")
def test_real_balance(tmp_path):
    result = build_balance(REAL, tmp_path)
    table = result["table"]

    assert len(table) == 9
    assert not table["flag"].any()  # no standardised difference reaches 0.1
    assert table["std_difference"].abs().max() < 0.05
    assert result["omnibus"]["permutation_min_p"] < 0.05
    assert (tmp_path / "balance.csv").exists()
