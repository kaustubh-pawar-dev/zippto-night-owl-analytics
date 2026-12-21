from dataclasses import replace

import pandas as pd
import pytest

from src.cleaning import build_clean
from src.cleaning.build_marts import build_marts
from src.config import load_settings
from src.economics.model import load_cost_model, order_economics
from src.economics.orders import build_order_economics

REAL = load_settings()


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    if not REAL.raw_zip.exists():
        pytest.skip("dataset not available")
    root = tmp_path_factory.mktemp("economics")
    settings = replace(
        REAL,
        raw_dir=root / "raw",
        processed_dir=root / "processed",
        quality_output_dir=root / "quality",
    )
    build_clean.run(settings)
    build_marts(settings)
    summary = build_order_economics(settings, root / "economics")
    table = pd.read_parquet(settings.processed_dir / "fact_order_economics.parquet")
    return settings, summary, table


def test_no_orders_added_or_lost(built):
    _, summary, table = built
    assert len(table) == 325642
    assert table["order_id"].is_unique
    assert summary["orders"].sum() == table["is_delivered"].sum()


def test_sql_matches_the_python_definition(built):
    """Two implementations of the same rule must agree on a random sample."""
    settings, _, table = built
    model = load_cost_model(settings.raw_dir)
    sample = table.sample(3000, random_state=settings.random_seed)

    for row in sample.itertuples():
        expected = order_economics(
            model, float(row.gmv), float(row.discount), float(row.delivery_fee),
            float(row.refund_amount), int(row.order_hour), bool(row.is_delivered),
        )
        assert row.contribution_margin == pytest.approx(
            expected["contribution_margin"], abs=1e-3
        )


def test_totals_reconcile(built):
    _, _, table = built
    difference = (
        table["net_revenue"].sum()
        - table["rider_cost_inr"].sum()
        - table["packaging_cost_inr"].sum()
        - table["contribution_margin"].sum()
    )
    assert difference == pytest.approx(0, abs=0.01)
