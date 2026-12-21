import pandas as pd
import pytest

from src.economics.profitability import break_even, sensitivity

ORDERS = pd.DataFrame({
    "contribution_margin": [50.0, 50.0],
    "rider_cost_inr": [58.0, 58.0],
    "gmv": [400.0, 600.0],
})
NIGHTS = pd.DataFrame({"store_cost": [300.0]})


def test_break_even_by_hand():
    result = break_even(ORDERS, NIGHTS, margin=0.2)

    assert result["break_even_orders_per_store_night"] == 6  # 300 / 50
    # 100 short per order; at a 20% margin that needs INR 500 more per basket.
    assert result["break_even_aov"] == pytest.approx(1000)


def test_break_even_is_refused_for_negative_margin():
    losing = ORDERS.assign(contribution_margin=-1.0)
    with pytest.raises(ValueError):
        break_even(losing, NIGHTS, margin=0.2)


def test_sensitivity_base_case():
    table = sensitivity(ORDERS, NIGHTS)
    base = table.query("volume_change == 0 and rider_cost_change == 0")

    assert base["fully_loaded_cm"].iloc[0] == -200
    assert len(table) == 30
