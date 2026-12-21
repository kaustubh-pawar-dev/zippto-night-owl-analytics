from dataclasses import replace

import pytest

from src.config import load_settings
from src.economics.model import CostModel, load_cost_model, order_economics
from src.ingestion.inventory import extract_raw_files

REAL = load_settings()
MODEL = CostModel(
    goods_margin=0.22,
    packaging_cost=7,
    night_store_cost=2300,
    rider_cost_by_hour={1: 58, 12: 34},
    refund_treatment="margin_on_refunded_goods",
    charge_cancelled=False,
)


# gmv, discount, fee, refund, hour, delivered, net revenue, margin (worked by hand)
@pytest.mark.parametrize(
    "gmv, discount, fee, refund, hour, delivered, revenue, margin",
    [
        (500, 50, 25, 0, 1, True, 124.0, 59.0),    # paid night order
        (500, 50, 0, 0, 1, True, 99.0, 34.0),      # free delivery
        (150, 0, 0, 0, 1, True, 33.0, -32.0),      # loses money
        (500, 50, 15, 0, 12, True, 114.0, 73.0),   # day order
        (500, 50, 25, 100, 1, True, 102.0, 37.0),  # partial refund
        (500, 50, 25, 0, 1, False, 0.0, 0.0),      # cancelled
    ],
)
def test_hand_checked_orders(
    gmv, discount, fee, refund, hour, delivered, revenue, margin
):
    result = order_economics(MODEL, gmv, discount, fee, refund, hour, delivered)
    assert result["net_revenue"] == pytest.approx(revenue)
    assert result["contribution_margin"] == pytest.approx(margin)


def test_full_cash_refund_is_more_severe():
    cash = replace(MODEL, refund_treatment="full_cash_refund")
    result = order_economics(cash, 500, 50, 25, 100, 1, True)
    assert result["contribution_margin"] == pytest.approx(-41.0)


def test_cancelled_orders_can_be_charged():
    charged = replace(MODEL, charge_cancelled=True)
    result = order_economics(charged, 500, 50, 25, 0, 1, False)
    assert result["contribution_margin"] == pytest.approx(-65.0)


@pytest.mark.skipif(not REAL.raw_zip.exists(), reason="dataset not available")
def test_real_cost_files(tmp_path):
    settings = replace(REAL, raw_dir=tmp_path)
    extract_raw_files(settings)
    model = load_cost_model(tmp_path)

    assert (model.goods_margin, model.packaging_cost) == (0.22, 7)
    assert model.night_store_cost == 2300
    assert model.rider_cost_by_hour[0] == 58
    assert model.rider_cost_by_hour[12] == 34
